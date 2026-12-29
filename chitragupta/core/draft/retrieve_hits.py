"""`draft retrieve search`'s hits, per unit, each with the figures its
text references."""

from typing import TypedDict

from chitragupta.core.draft import figure_refs
from chitragupta.core.corpus.retrieval import iterative as retrieval_iterative
from chitragupta.core.corpus import passages
from chitragupta.core.draft.figure_refs import FigureRefs
from chitragupta.core.corpus.retrieval import rank


class SearchHit(TypedDict):
    citekey: str
    title: str | None
    score: float
    text: str
    page: int | None
    passage_index: int | None
    figures: FigureRefs | None
    figures_next: list[str]


def document_hits(query: str, k: int, chars: int, collection, y_prev) -> dict:
    if y_prev:
        found, truncated, missing = retrieval_iterative.search_iterative(
            query, y_prev, k=k, snippet_chars=chars, collection=collection
        )
    else:
        (found, missing), truncated = rank(query, k, chars, collection), False
    resolver = figure_refs.Resolver()
    hits = [
        SearchHit(
            citekey=r.citekey,
            title=r.title,
            score=r.score,
            text=r.snippet,
            page=None,
            passage_index=None,
            figures=resolver.resolve(r.citekey, r.snippet),
            figures_next=[],
        )
        for r in found
    ]
    return {
        "y_prev_truncated": truncated,
        "missing_parsed": missing,
        "without_sidecar": 0,
        "results": hits,
    }


def passage_hits(query: str, k: int, collection) -> dict:
    # So the default unit never pays for this ranker.
    from chitragupta.core.corpus.retrieval import passages as retrieval_passages

    found = retrieval_passages.search_passages(query, k=k, collection=collection)
    resolver = figure_refs.Resolver()
    hits = []
    for r in found.results:
        figures = resolver.resolve(r.citekey, r.text)
        following = (passages.corpus_passages(r.citekey) or [])[r.passage_index + 1 :][:1]
        after = resolver.resolve(r.citekey, following[0].text)["cites"] if following else []
        hits.append(
            SearchHit(
                citekey=r.citekey,
                title=r.title,
                score=r.score,
                text=r.text,
                page=r.page,
                passage_index=r.passage_index,
                figures=figures,
                figures_next=[cite for cite in after if cite not in figures["cites"]],
            )
        )
    return {
        "y_prev_truncated": False,
        "missing_parsed": 0,
        "without_sidecar": found.without_sidecar,
        "results": hits,
    }
