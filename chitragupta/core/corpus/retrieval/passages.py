"""BM25 whose unit is a paragraph rather than a whole document: the ranked object and the displayed
object are the same, verbatim, with its page.

Scores of the two units are on different scales and must never be sorted into one list. Field
weights are not applied here by design: weighting a paragraph for its paper's title would pool what
this keeps apart.
"""

# A well-matched paper has a passage per paragraph, so this unit needs
# `config.MAX_PASSAGES_PER_SOURCE`. No over-fetch multiplier: `bm25_scores` returns every scoring
# passage, so `_capped` walks the whole ranked list.

from dataclasses import dataclass

from chitragupta.core import collection_filter
from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus import passages
from chitragupta.core.corpus.retrieval import (
    passages_cache as retrieval_passages_cache,
    scoring as retrieval_scoring,
)
from chitragupta.core.corpus.retrieval import query_terms


@dataclass
class PassageResult:
    """`text` is verbatim and quotable, from the corpus layer's sidecar."""

    citekey: str
    title: str
    score: float
    text: str
    page: int | None
    passage_index: int
    label: str | None


@dataclass
class PassageSearch:
    """A `pdftotext` parse leaves no sidecar and so is absent, not ranked low: the gap is reported
    in `without_sidecar`.
    """

    results: list[PassageResult]
    without_sidecar: int


def _capped(ranked: list, k: int) -> list:
    """`ranked` is sorted, so each source keeps its best passages."""
    limit = config.MAX_PASSAGES_PER_SOURCE
    seen: dict[str, int] = {}
    kept = []
    for key, score in ranked:
        citekey = key[0]
        if seen.get(citekey, 0) >= limit:
            continue
        seen[citekey] = seen.get(citekey, 0) + 1
        kept.append((key, score))
        if len(kept) == k:
            break
    return kept


def _results(ranked: list, by_citekey: dict) -> list[PassageResult]:
    """Re-reads each winner's sidecar, as the index holds term counts only. A position that no
    longer resolves (a re-parse landed in between) is dropped, not raised.
    """
    found = []
    for (citekey, i), score in ranked:
        current = passages.corpus_passages(citekey) or []
        if i >= len(current):
            continue
        passage = current[i]
        found.append(
            PassageResult(
                citekey=citekey,
                title=by_citekey[citekey]["title"],
                score=score,
                text=passage.text,
                page=passage.page,
                passage_index=i,
                label=passage.label,
            )
        )
    return found


def search_passages(query: str, k: int = 5, collection: str | None = None) -> PassageSearch:
    """`collection` filters the ranking, not the index: narrowing the index would change every IDF.
    Ties break on `(citekey, passage_index)`, never on `set` order.
    """
    terms, _added = query_terms(query)
    if not terms:
        return PassageSearch([], 0)

    with ledger.reading() as con:
        items = ledger.all_items(con)
        members = collection_filter.members(con, items, collection)

    index, without_sidecar = retrieval_passages_cache.load_index(items)
    scores = retrieval_scoring.bm25_scores(index, terms)
    by_citekey = {item["citekey"]: item for item in items}
    if members is not None:
        scores = {key: score for key, score in scores.items() if key[0] in members}
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return PassageSearch(_results(_capped(ranked, k), by_citekey), without_sidecar)
