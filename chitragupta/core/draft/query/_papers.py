"""A result's papers: the ledger's title and year beside the passages shown."""

from typing import TypedDict

from chitragupta.core.corpus import ledger
from chitragupta.core.draft.query._passages import PassageRef, QueryPassage, resolve


class QueryPaper(TypedDict):
    citekey: str
    title: str | None
    year: str | None
    passages: list[QueryPassage]


def with_titles(citekeys: list[str], passages: dict[str, list[QueryPassage]]) -> list[QueryPaper]:
    with ledger.reading() as con:
        rows = ledger.rows_for_citekeys(con, "citekey, title, year", citekeys)
    named = {row[0]: (row[1], row[2]) for row in rows}
    return [
        QueryPaper(
            citekey=citekey,
            title=named[citekey][0],
            year=named[citekey][1],
            passages=passages.get(citekey, []),
        )
        for citekey in citekeys
    ]


def papers_of(query: str, refs: list[PassageRef]) -> list[QueryPaper]:
    """The result those references came from, read again without searching."""
    found: dict[str, list[QueryPassage]] = {}
    for passage in resolve(query, refs):
        found.setdefault(passage["citekey"], []).append(passage)
    return with_titles(list(found), found)


def passages_of(papers: list[QueryPaper]) -> list[QueryPassage]:
    return [passage for paper in papers for passage in paper["passages"]]
