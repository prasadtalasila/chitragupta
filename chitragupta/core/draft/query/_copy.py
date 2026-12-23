"""A query and its passages as plain text, each passage quoted and cited."""

from datetime import date

from chitragupta.core.draft.query._collections import QueryCollection
from chitragupta.core.draft.query._papers import QueryPaper, passages_of
from chitragupta.core.draft.query._passages import Mode, QueryPassage
from chitragupta.core.draft.query._store import QuerySummary
from chitragupta.core.draft.query._summary import cited


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _quoted(passage: QueryPassage) -> str:
    return f'"{" ".join(passage["text"].split())}" {cited(passage)}'


def _paper(paper: QueryPaper) -> str:
    year = f" ({paper['year']})" if paper["year"] else ""
    return "\n".join(
        [f"{paper['title'] or paper['citekey']}{year}", *map(_quoted, paper["passages"])]
    )


def copied(
    query: str,
    mode: Mode,
    day: str,
    papers: list[QueryPaper],
    summary: QuerySummary | None,
    collection: QueryCollection | None = None,
) -> str:
    """`day` is an ISO date, or a time that starts with one."""
    on = date.fromisoformat(day[:10])
    counts = f"{_count(len(papers), 'paper')}, {_count(len(passages_of(papers)), 'passage')}"
    within = f" in {collection['name']}" if collection else ""
    parts = [
        f"Query: {query}\n{mode.capitalize()} search{within}, {on.day} {on:%b %Y}. {counts}.",
        *([f"Summary written by the agent\n{summary['text'].strip()}"] if summary else []),
        *map(_paper, papers),
    ]
    return "\n\n".join(parts) + "\n"
