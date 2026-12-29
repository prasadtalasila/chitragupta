"""Two-round retrieval with a human's own hand-edited prose as the second round's context. No model
writes the query, so retrieval stays deterministic (docs/RAG.md). Both rounds score the whole corpus
whatever `k`, so capping each round and the merge at `k` loses no candidate.
"""

from typing import NamedTuple

from chitragupta.core.corpus.retrieval import SearchResult, _query_terms, rank

# So a long section cannot swamp the sub-theme's own terms. Not measured.
Y_PREV_MAX_CHARS = 1500


class Iterative(NamedTuple):
    results: list[SearchResult]
    truncated: bool
    missing_parsed: int


def _bound_y_prev(y_prev: str, limit: int = Y_PREV_MAX_CHARS) -> tuple[str, bool]:
    """Cut on a word boundary where possible. Returns `(text, truncated)`; blank input gives `("",
    False)`.
    """
    flat = " ".join(y_prev.split())
    if len(flat) <= limit:
        return flat, False
    cut = flat[:limit].rsplit(" ", 1)[0]
    return cut, True


def search_iterative(
    query: str,
    y_prev: str,
    k: int = 5,
    snippet_chars: int = 500,
    collection: str | None = None,
) -> Iterative:
    """Merged by citekey (higher score wins), sorted by score then citekey, sliced to `k`. Round 2
    is skipped when `y_prev` bounds to nothing or `query` has no terms.
    """
    round1 = rank(query, k, snippet_chars, collection)
    bounded, truncated = _bound_y_prev(y_prev)
    if not bounded or not _query_terms(query):
        return Iterative(round1.results, truncated, round1.missing_parsed)

    # As `context`, not appended to the query: it is ranked on, but never spelling-corrected.
    round2 = rank(query, k, snippet_chars, collection, context=bounded)
    merged: dict[str, SearchResult] = {}
    for result in (*round1.results, *round2.results):
        current = merged.get(result.citekey)
        if current is None or result.score > current.score:
            merged[result.citekey] = result
    ranked = sorted(merged.values(), key=lambda r: (-r.score, r.citekey))
    return Iterative(ranked[:k], truncated, round2.missing_parsed)
