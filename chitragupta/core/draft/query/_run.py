"""`draft query run`: papers ranked for a query, each with its best passages."""

from chitragupta.core import config, results
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus import retrieval
from chitragupta.core.draft.query import _store
from chitragupta.core.draft.query._collections import (
    QueryCollection,
    named,
    slug_of,
    without_text,
)
from chitragupta.core.draft.query._papers import QueryPaper, passages_of, with_titles
from chitragupta.core.draft.query._passages import Mode, best_passages
from chitragupta.core.draft.query._semantic import semantic_papers
from chitragupta.core.draft.query._summary import DEFAULT_WORDS, refuse_length, summary_prompt
from chitragupta.core.draft.retrieve import announced
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused

DEFAULT_K = 10
NO_PROMPT = "--words sets the length --prompt asks for; give both, or neither."
NOTHING = "The corpus returned nothing for this query."
NOTHING_IN = "No paper in {name} answers this query."


class QueryRunPayload(Envelope, results.Noted):
    query: str
    mode: Mode
    # The only papers searched; null for all of them.
    collection: QueryCollection | None
    # The searched words; empty for a semantic run.
    terms: list[str]
    reranked: bool
    k: int
    papers: list[QueryPaper]
    # Parsed papers whose text is missing.
    unsearched: int
    # Why `papers` is empty.
    reason: str | None
    prompt: str | None
    saved: str | None


RUN = Invocation(
    "draft query run",
    Positional("query"),
    Flag("semantic", "--semantic"),
    Option("collection", "--collection"),
    Option("k", "--k", kind="int", default=DEFAULT_K),
    Flag("prompt", "--prompt"),
    Option("words", "--words", kind="int"),
    Flag("save", "--save"),
)


def _nothing(held: QueryCollection | None) -> str:
    return NOTHING_IN.format(name=held["name"]) if held else NOTHING


def _limit(words: int | None, prompt: bool) -> int:
    if words is None:
        return DEFAULT_WORDS
    if not prompt:
        raise UsageRefused(NO_PROMPT)
    refuse_length(words)
    return words


@results.command(RUN)
@ledger.unreadable_refused()
def build_query_run(
    query: str,
    *,
    semantic: bool = False,
    collection: str | None = None,
    k: int = DEFAULT_K,
    prompt: bool = False,
    words: int | None = None,
    save: bool = False,
) -> QueryRunPayload:
    limit = _limit(words, prompt)
    held = named(collection)
    slug = slug_of(held)
    terms: list[str] = []
    unsearched = 0
    if semantic:
        ranked, passages = semantic_papers(query, k, slug)
    else:
        _expanded, terms = announced(query)
        ranking = retrieval.rank(query, k, collection=slug)
        unsearched = ranking.missing_parsed if slug is None else without_text(slug)
        ranked = [found.citekey for found in ranking.results]
        passages = best_passages(ranked, terms, query)
    papers = with_titles(ranked, passages)
    shown = passages_of(papers)
    mode: Mode = "semantic" if semantic else "keyword"
    return QueryRunPayload(
        query=query,
        mode=mode,
        collection=held,
        terms=terms,
        reranked=semantic and config.RERANK,
        k=k,
        papers=papers,
        unsearched=unsearched,
        reason=None if papers else _nothing(held),
        prompt=summary_prompt(query, shown, limit) if prompt and shown else None,
        saved=_store.save(query, mode, k, papers, collection=slug)["id"] if save else None,
    )
