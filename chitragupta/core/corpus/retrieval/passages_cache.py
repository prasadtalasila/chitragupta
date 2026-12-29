"""The incremental cache for the passage-level BM25 index. Separate from `cache.py`: this
one is invalidated by the passage sidecar, that one by the parsed `.txt`.
"""

from chitragupta.core.corpus.passages import _reference_cut
from chitragupta.core.corpus import _tokens, passages
from chitragupta.core import config
from chitragupta.core.corpus.retrieval._json_cache import MemoisedJson
from chitragupta.core.corpus.retrieval import _tokenize

# Headings and titles are left out: length normalization lets a short heading matching the query
# outrank every real paragraph.
_INDEXED_LABELS = frozenset({"text", "list_item", "table", "formula"})

# Bumped by hand for a non-tokenizer change; `_tokens.index_version` moves with the tokenizer.
_INDEX_SCHEMA_VERSION = _tokens.index_version(2)


def passage_stats(found: list) -> list[dict]:
    """`i` is the position in `passages.corpus_passages`' list, so a caller can look a passage up
    again. Passages from the reference heading on are dropped: a title-stuffed bibliography entry
    would outrank real prose.
    """
    cut = _reference_cut.reference_cut_index(found)
    stats = []
    for i, passage in enumerate(found if cut is None else found[:cut]):
        if passage.label not in _INDEXED_LABELS:
            continue
        tokens = _tokenize(passage.text or "")
        if len(tokens) < config.MIN_PASSAGE_TOKENS:
            continue
        freqs: dict[str, int] = {}
        for token in tokens:
            freqs[token] = freqs.get(token, 0) + 1
        stats.append({"i": i, "length": len(tokens), "term_freqs": freqs})
    return stats


def _fingerprint(item) -> list:
    """Includes the sidecar's stat, since here the sidecar is the source, and `MIN_PASSAGE_TOKENS`,
    which decides what enters the index.
    """
    sidecar = passages.sidecar_path(item["citekey"])
    try:
        st = sidecar.stat()
        stamp = [True, st.st_size, st.st_mtime_ns]
    except OSError:
        stamp = [False, 0, 0]
    return [item["parsed_path"] or "", item["status"], config.MIN_PASSAGE_TOKENS, *stamp]


# A stale memo can only serve an entry still matching `_fingerprint(item)`. `_forget_cache` is for
# a caller that rewrote a sidecar in-process.
_CACHE = MemoisedJson(lambda: config.RETRIEVAL_PASSAGE_INDEX_PATH, _INDEX_SCHEMA_VERSION)
_load_cache = _CACHE.load
_save_cache = _CACHE.save
_forget_cache = _CACHE.forget


def _cached_entry(entry, fp: list) -> "dict | None":
    """None as well for a matching fingerprint with a bad payload."""
    if not isinstance(entry, dict) or entry.get("fingerprint") != fp:
        return None
    if not isinstance(entry.get("passages"), list) or not isinstance(entry.get("sidecar"), bool):
        return None
    return entry


def load_index(items: list) -> "tuple[dict, int]":
    """The `(citekey, passage_index)`-keyed scoring index, and how many parsed items had no sidecar.
    Only `status == 'parsed'` rows: a failed re-parse leaves `parsed_path` naming superseded text.
    """
    cached = _load_cache()
    current = {item["citekey"] for item in items}
    new_cache: dict = {}
    index: dict = {}
    without_sidecar = 0
    changed = bool(set(cached) - current)
    for item in items:
        if item["status"] != "parsed":
            continue
        citekey = item["citekey"]
        fp = _fingerprint(item)
        entry = _cached_entry(cached.get(citekey), fp)
        if entry is None:
            entry = _build_entry(citekey, fp)
            changed = True
        new_cache[citekey] = entry
        # `sidecar`, not `not entry["passages"]`: every passage under the token floor is not a
        # missing sidecar, and needs no re-parse.
        if not entry["sidecar"]:
            without_sidecar += 1
        for stat in entry["passages"]:
            index[(citekey, stat["i"])] = stat
    if changed:
        _save_cache(new_cache)
    return index, without_sidecar


def _build_entry(citekey: str, fp: list) -> dict:
    found = passages.corpus_passages(citekey)
    return {
        "fingerprint": fp,
        "sidecar": found is not None,
        "passages": passage_stats(found or []),
    }
