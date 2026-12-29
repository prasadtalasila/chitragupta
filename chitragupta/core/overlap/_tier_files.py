"""One document's fingerprint on disk, for each tier that reads documents by their n-grams."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.citekey_safety import citekey_path


def _fingerprint_key(pdf_hash: str, parsed_path: str) -> list:
    try:
        st = Path(parsed_path).stat()
    except OSError:
        return [pdf_hash, None, None]
    return [pdf_hash, st.st_size, st.st_mtime_ns]


@dataclass
class DocFingerprint:
    citekey: str
    key: list
    n: int
    # `(gram, page, position)`. In position (and so page) order for tier 1; for tier 2 `position`
    # is the original index of the first stemmed word, and even positions come before odd ones.
    postings: list[tuple[int, int, int]]


@dataclass(frozen=True)
class Tier:
    """What tells one tier's caches from the other's. Each has its own files and its own version,
    so a change to one never rebuilds the other. The names and the versions are what a cache
    already on disk is found and believed by.
    """

    doc_suffix: str
    index_stem: str
    tokenizer_version: str
    header_version: int
    # Called on a cache miss, with (citekey, pdf_hash, parsed_path, n).
    build: "Callable[[str, str, str, int], DocFingerprint]"
    # Whether a scan says that an index read by another version is being rebuilt.
    announces_rebuild: bool = False


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(path, json.dumps(payload))


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(path, data)


def _parse_cached_postings(
    data: object, key: list, n: int, tokenizer_version: int
) -> "list[tuple[int, int, int]] | None":
    """`None` for any cache miss."""
    if not isinstance(data, dict):
        return None
    if data.get("tokenizer_version") != tokenizer_version or data.get("n") != n:
        return None
    if data.get("key") != key:
        return None
    postings = data.get("postings")
    if not isinstance(postings, list):
        return None
    try:
        return [(int(h), int(p), int(pos)) for h, p, pos in postings]
    except (TypeError, ValueError):
        return None


def _doc_cache_path(tier: Tier, citekey: str) -> Path:
    return citekey_path(config.OVERLAP_DIR / "docs", citekey, tier.doc_suffix)


def _load_doc_cache(tier: Tier, citekey: str, key: list, n: int) -> "DocFingerprint | None":
    """`None` for any cache miss, never raising."""
    try:
        with open(_doc_cache_path(tier, citekey), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
    postings = _parse_cached_postings(data, key, n, tier.tokenizer_version)
    if postings is None:
        return None
    return DocFingerprint(citekey=citekey, key=key, n=n, postings=postings)


def _save_doc_cache(tier: Tier, fp: DocFingerprint) -> None:
    payload = {
        "tokenizer_version": tier.tokenizer_version,
        "n": fp.n,
        "key": fp.key,
        "postings": [list(p) for p in fp.postings],
    }
    _atomic_write_json(_doc_cache_path(tier, fp.citekey), payload)


def fingerprint(
    tier: Tier, citekey: str, pdf_hash: str, parsed_path: str, n: int
) -> DocFingerprint:
    cached = _load_doc_cache(tier, citekey, _fingerprint_key(pdf_hash, parsed_path), n)
    if cached is not None:
        return cached
    fp = tier.build(citekey, pdf_hash, parsed_path, n)
    _save_doc_cache(tier, fp)
    return fp
