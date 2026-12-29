"""The merged corpus-wide n-gram index of each tier: a `.bin` and the `.json` that describes it."""

import hashlib
import json
from array import array
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.overlap._tier_files import (
    Tier,
    _atomic_write_bytes,
    _atomic_write_json,
    _fingerprint_key,
    fingerprint,
)
from chitragupta.core.overlap.doc_index import DEFAULT_N
from chitragupta.core.overlap import doc_index
from chitragupta.core.overlap.ledger_items import _ledger_items

REBUILDING = (
    "rebuilding the overlap index once: this version reads words differently, so the first scan "
    "takes as long as the very first one did; later scans are quick again"
)


@dataclass
class CorpusIndex:
    n: int
    citekeys: list[str]  # id -> citekey, sorted
    grams: "array[int]"  # sorted 'Q', parallel to the three below
    citekey_ids: "array[int]"  # 'I'
    pages: "array[int]"  # 'I'
    positions: "array[int]"  # 'I'


def _index_header_path(tier: Tier) -> Path:
    return config.OVERLAP_DIR / f"{tier.index_stem}.json"


def _index_bin_path(tier: Tier) -> Path:
    return config.OVERLAP_DIR / f"{tier.index_stem}.bin"


def _corpus_key(doc_keys: list[tuple[str, list]]) -> str:
    """Changes if any fingerprint would, or a document comes or goes."""
    payload = json.dumps(sorted(doc_keys), sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _checked_corpus_index_header(
    header: object, corpus_key: str, n: int, tokenizer_version: int, header_version: int
) -> "tuple[list, int] | None":
    if not isinstance(header, dict):
        return None
    if (
        header.get("version") != header_version
        or header.get("tokenizer_version") != tokenizer_version
        or header.get("n") != n
        or header.get("key") != corpus_key
    ):
        return None
    citekeys = header.get("citekeys")
    count = header.get("count")
    if not isinstance(citekeys, list) or not isinstance(count, int) or count < 0:
        return None
    return citekeys, count


def _unpack_index_arrays(raw: bytes, count: int) -> "tuple[array, array, array, array] | None":
    """`None` if the length doesn't match `count`: rebuild rather than misread a truncated file."""
    expected_len = count * (8 + 4 + 4 + 4)
    if len(raw) != expected_len:
        return None
    grams: "array[int]" = array("Q")
    grams.frombytes(raw[: count * 8])
    offset = count * 8
    citekey_ids: "array[int]" = array("I")
    citekey_ids.frombytes(raw[offset : offset + count * 4])
    offset += count * 4
    pages: "array[int]" = array("I")
    pages.frombytes(raw[offset : offset + count * 4])
    offset += count * 4
    positions: "array[int]" = array("I")
    positions.frombytes(raw[offset : offset + count * 4])
    return grams, citekey_ids, pages, positions


def _parse_corpus_index_binary(
    header: object,
    corpus_key: str,
    n: int,
    tokenizer_version: int,
    header_version: int,
    bin_path: Path,
) -> "tuple[list, array, array, array, array] | None":
    """`None` for any cache miss."""
    checked = _checked_corpus_index_header(header, corpus_key, n, tokenizer_version, header_version)
    if checked is None:
        return None
    citekeys, count = checked
    try:
        raw = bin_path.read_bytes()
    except OSError:
        return None
    unpacked = _unpack_index_arrays(raw, count)
    if unpacked is None:
        return None
    grams, citekey_ids, pages, positions = unpacked
    return citekeys, grams, citekey_ids, pages, positions


def _is_of_another_version(header: object, tier: Tier) -> bool:
    if not isinstance(header, dict):
        return False
    return header.get("tokenizer_version") not in (None, tier.tokenizer_version)


def _load_corpus_index(tier: Tier, n: int, corpus_key: str) -> "CorpusIndex | None":
    try:
        with open(_index_header_path(tier), encoding="utf-8") as f:
            header = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
    if tier.announces_rebuild and _is_of_another_version(header, tier):
        events.note(REBUILDING)
    parsed = _parse_corpus_index_binary(
        header, corpus_key, n, tier.tokenizer_version, tier.header_version, _index_bin_path(tier)
    )
    if parsed is None:
        return None
    citekeys, grams, citekey_ids, pages, positions = parsed
    return CorpusIndex(
        n=n,
        citekeys=citekeys,
        grams=grams,
        citekey_ids=citekey_ids,
        pages=pages,
        positions=positions,
    )


def _save_corpus_index(tier: Tier, index: CorpusIndex, corpus_key: str) -> None:
    raw = (
        index.grams.tobytes()
        + index.citekey_ids.tobytes()
        + index.pages.tobytes()
        + index.positions.tobytes()
    )
    _atomic_write_bytes(_index_bin_path(tier), raw)
    header = {
        "version": tier.header_version,
        "tokenizer_version": tier.tokenizer_version,
        "n": index.n,
        "key": corpus_key,
        "citekeys": index.citekeys,
        "count": len(index.grams),
    }
    # Written after index.bin: a crash between leaves a key mismatch, which the loader reads as a
    # cache miss.
    _atomic_write_json(_index_header_path(tier), header)


def merged_index(tier: Tier, n: int) -> CorpusIndex:
    """Only documents whose key changed are re-fingerprinted."""
    items = _ledger_items()
    corpus_key = _corpus_key(
        [
            (citekey, _fingerprint_key(pdf_hash, parsed_path))
            for citekey, pdf_hash, parsed_path in items
        ]
    )
    cached = _load_corpus_index(tier, n, corpus_key)
    if cached is not None:
        return cached

    by_citekey = {citekey: (pdf_hash, parsed_path) for citekey, pdf_hash, parsed_path in items}
    citekeys_sorted = sorted(by_citekey)
    id_by_citekey = {citekey: i for i, citekey in enumerate(citekeys_sorted)}

    # Typed arrays, not 4-tuples: at millions of grams boxed tuples near a gigabyte.
    unsorted_grams, unsorted_citekey_ids, unsorted_pages, unsorted_positions = (
        array("Q"),
        array("I"),
        array("I"),
        array("I"),
    )
    for citekey in citekeys_sorted:
        pdf_hash, parsed_path = by_citekey[citekey]
        fp = fingerprint(tier, citekey, pdf_hash, parsed_path, n)
        citekey_id = id_by_citekey[citekey]
        for gram_hash, page, position in fp.postings:
            unsorted_grams.append(gram_hash)
            unsorted_citekey_ids.append(citekey_id)
            unsorted_pages.append(page)
            unsorted_positions.append(position)

    order = sorted(range(len(unsorted_grams)), key=unsorted_grams.__getitem__)

    index = CorpusIndex(
        n=n,
        citekeys=citekeys_sorted,
        grams=array("Q", (unsorted_grams[i] for i in order)),
        citekey_ids=array("I", (unsorted_citekey_ids[i] for i in order)),
        pages=array("I", (unsorted_pages[i] for i in order)),
        positions=array("I", (unsorted_positions[i] for i in order)),
    )
    _save_corpus_index(tier, index, corpus_key)
    return index


def build_corpus_index(n: int = DEFAULT_N) -> CorpusIndex:
    return merged_index(doc_index.TIER, n)
