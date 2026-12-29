"""The ledger snapshot one drift sweep shares: rows, collection names and a throwaway BM25 index."""

import sqlite3

from chitragupta.core.corpus import bib_collections, ledger
from chitragupta.core import ledger_tables
from chitragupta.core.corpus.retrieval import cache as retrieval_cache

# Matches `survey-writer`'s `search(sub_theme, k=15)`, so a paper is surfaced iff the draft's
# original search would have shown it.
CANDIDATE_K = 15


class Corpus:
    """A sweep pays for the read once; the index is built lazily."""

    def __init__(self, rows: list[sqlite3.Row]) -> None:
        self.rows = rows
        self.citekeys = {row["citekey"] for row in rows}
        self.titles = {row["citekey"]: row["title"] or "" for row in rows}
        self.collections = {row["citekey"]: bib_collections.of_row(row) for row in rows}
        self._index: dict | None = None
        self._names: dict[str, str] | None = None
        self._renames: dict[str, tuple[str, str, bool]] | None = None
        self._stale: set[str] | None = None

    @property
    def index(self) -> dict:
        if self._index is None:
            # A report must not write the cache it inspects.
            from chitragupta.core.corpus import retrieval

            self._index = retrieval_cache.read_only_index(self.rows, retrieval._tokenize_item)
        return self._index

    @property
    def stale(self) -> set[str]:
        """Their rows still wait for `--remove-stale`; none when the ledger cannot be read."""
        if self._stale is None:
            try:
                with ledger.reading() as con:
                    self._stale = ledger_tables.stale(con)
            except (ledger.NoLedger, sqlite3.Error):
                self._stale = set()
        return self._stale

    @property
    def renames(self) -> dict[str, tuple[str, str, bool]]:
        """None when the ledger cannot be read."""
        if self._renames is None:
            try:
                with ledger.reading() as con:
                    self._renames = ledger_tables.renames(con)
            except (ledger.NoLedger, sqlite3.Error):
                self._renames = {}
        return self._renames

    @property
    def names(self) -> dict[str, str]:
        """Read only if a recorded query was scoped; none when the ledger cannot be read."""
        if self._names is None:
            try:
                with ledger.reading() as con:
                    self._names = ledger_tables.collection_names(con)
            except (ledger.NoLedger, sqlite3.Error):
                self._names = {}
        return self._names

    def resolve(
        self, queries: list[tuple[str, str]], fallback: str = ""
    ) -> tuple[list[tuple[str, str]], list[str]]:
        """Also returns the recorded collections that no longer name one: reported, not filtered on,
        since an empty result reads as "no drift". `fallback` is `scope.md`'s current collection:
        the log is append-only, so after a re-scope the scope is used instead.
        """
        paths = [path for paths in self.collections.values() for path in paths]
        resolved, unresolved = [], []
        for query, collection in queries:
            try:
                slug = bib_collections.resolve(collection, self.names, paths) if collection else ""
            except (bib_collections.UnknownCollection, bib_collections.AmbiguousCollection):
                try:
                    resolved.append((query, bib_collections.resolve(fallback, self.names, paths)))
                    continue
                except (bib_collections.UnknownCollection, bib_collections.AmbiguousCollection):
                    pass
                if collection not in unresolved:
                    unresolved.append(collection)
                continue
            resolved.append((query, slug))
        return resolved, unresolved

    def matches(self, queries: list[tuple[str, str]], k: int = CANDIDATE_K) -> dict[str, list[str]]:
        """A scoped query is filtered *before* taking top-k, as `retrieval.search()` does; filtering
        after reports the wrong k.
        """
        from chitragupta.core.corpus import retrieval

        hits: dict[str, list[str]] = {}
        with retrieval_cache.held_stats():
            for query, collection in queries:
                self._rank(retrieval, query, collection, k, hits)
        return hits

    def _rank(self, retrieval, query: str, collection: str, k: int, hits: dict) -> None:
        terms, _added = retrieval.query_terms(query)
        if not terms:
            return
        scores = retrieval._bm25_scores(self.index, terms)
        if collection:
            scores = {
                citekey: score
                for citekey, score in scores.items()
                if bib_collections.matches(self.collections.get(citekey, ()), collection)
            }
        # Ties broken by citekey so reruns report the same order.
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:k]
        for citekey, _score in ranked:
            hits.setdefault(citekey, []).append(query)
