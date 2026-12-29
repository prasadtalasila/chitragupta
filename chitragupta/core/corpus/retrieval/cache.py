"""The incremental term-frequency cache `retrieval.search` builds its BM25 index from.

`read_only_index` is the same assembly without the write, for callers that must not change the
cache. The package imports `_load_index` at its bottom to avoid a circular import.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from chitragupta.core.corpus import _tokens
from chitragupta.core import config
from chitragupta.core import ledger_paths
from chitragupta.core.corpus.retrieval._json_cache import MemoisedJson

# Bump when the rule for what a parsed file's text counts as changes while the file stays
# byte-identical, which `_fingerprint` cannot see. Tokenizer edits move it automatically. The
# passage sidecar is not in `_fingerprint`: clear_sidecar runs before every re-parse, so it cannot
# move without the .txt's mtime moving.
_INDEX_SCHEMA_VERSION = _tokens.index_version(5)


# Confined here as well as at `_full_text`: this fingerprint decides whether `_full_text` runs, so
# a repointed row must fingerprint as `(False, 0, 0)` or the cache would serve the leaked text.
def _parsed_file_stat(parsed_path: str | None) -> tuple[bool, int, int]:
    held = _HELD.get()
    if held is not None and parsed_path in held:
        return held[parsed_path]
    found = _stat_of(parsed_path)
    if held is not None:
        held[parsed_path] = found
    return found


def _stat_of(parsed_path: str | None) -> tuple[bool, int, int]:
    parsed = ledger_paths.parsed_file(parsed_path)
    if parsed:
        try:
            st = parsed.stat()
            return True, st.st_size, st.st_mtime_ns
        except OSError:
            pass
    return False, 0, 0


_HELD: ContextVar[dict | None] = ContextVar("held_parsed_stats", default=None)


@contextmanager
def held_stats() -> Iterator[None]:
    """Each parsed file is stat'ed once inside this scope, not once per query; only for a read that
    writes no parsed file. Nested, it reuses the outer one.
    """
    if _HELD.get() is not None:
        yield
        return
    token = _HELD.set({})
    try:
        yield
    finally:
        _HELD.reset(token)


def _fingerprint(item) -> list:
    # `status` too: a failed parse can leave the file identical while the row leaves 'parsed', and
    # the cache must not serve it.
    exists, size, mtime_ns = _parsed_file_stat(item["parsed_path"])
    return [item["title"] or "", item["parsed_path"] or "", item["status"], exists, size, mtime_ns]


# A stale memo can only serve an entry still matching `_fingerprint(item)`, never superseded text.
_CACHE = MemoisedJson(lambda: config.RETRIEVAL_INDEX_PATH, _INDEX_SCHEMA_VERSION)
_load_cache = _CACHE.load
_save_cache = _CACHE.save
_forget_cache = _CACHE.forget


def _load_index(items: list, tokenize_item) -> tuple[dict, int]:
    """Also returns the count of rows marked `parsed` whose file is missing, indexed on their title
    alone. Any cache problem is a cache miss: rebuild rather than fail the search.
    """
    cached = _load_cache()
    current_citekeys = {item["citekey"] for item in items}
    new_index = {}
    changed = bool(set(cached) - current_citekeys)
    missing_parsed = 0
    for item in items:
        citekey = item["citekey"]
        fp = _fingerprint(item)
        # From the fingerprint, so a fully cached run counts it too. fp[2] is the status, fp[3]
        # "file exists".
        missing_parsed += fp[2] == "parsed" and not fp[3]
        cached_entry = cached.get(citekey)
        if _reusable(cached_entry, fp):
            new_index[citekey] = cached_entry
        else:
            new_index[citekey] = {"fingerprint": fp, **tokenize_item(item)}
            changed = True
    if changed:
        _save_cache(new_index)
    return new_index, missing_parsed


def _reusable(entry, fingerprint: list) -> bool:
    """The fingerprint matches and the shape is what `bm25_scores` reads. Shared, so both builders
    agree.
    """
    return (
        isinstance(entry, dict)
        and entry.get("fingerprint") == fingerprint
        and isinstance(entry.get("term_freqs"), dict)
        and isinstance(entry.get("length"), int)
    )


# `read_only_index`'s last `(key, index)`. One value, rebound whole, so no thread can read one
# call's key with another's index.
_READ_ONLY_MEMO: tuple | None = None


def read_only_index(rows: list, tokenize_item) -> dict:
    """Never saved: a report built on `_load_index` would change what it reports on."""
    global _READ_ONLY_MEMO
    fingerprints = [_fingerprint(row) for row in rows]
    # Sorted: callers read the same rows in different orders.
    key = (
        tokenize_item,
        tuple(sorted((row["citekey"], tuple(fp)) for row, fp in zip(rows, fingerprints))),
    )
    memo = _READ_ONLY_MEMO
    if memo is not None and memo[0] == key:
        return memo[1]
    cached = _load_cache()
    index = {}
    for row, fingerprint in zip(rows, fingerprints):
        entry = cached.get(row["citekey"])
        index[row["citekey"]] = entry if _reusable(entry, fingerprint) else tokenize_item(row)
    _READ_ONLY_MEMO = (key, index)
    return index
