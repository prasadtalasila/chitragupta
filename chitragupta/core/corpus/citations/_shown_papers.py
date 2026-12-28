"""Which papers and links an answer shows: of the whole network, or around the chosen papers."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from chitragupta.core.corpus.citations import _around, _filters
from chitragupta.core.corpus.citations._fields import Field, recounted
from chitragupta.core.corpus.citations._papers import Paper
from chitragupta.core.corpus.citations._years import estimated


@dataclass(frozen=True)
class Query:
    filters: tuple[_filters.Filter, ...]
    sort: str
    desc: bool
    sorted: bool  # whether an order was asked for


@dataclass(frozen=True)
class Shown:  # pylint: disable=too-many-instance-attributes
    papers: list[Paper]
    edges: list[tuple[str, str]]
    hidden: list[_filters.Hidden]
    hidden_total: int
    fields: list[Field]
    around: _around.Around | None = None


def whole(
    links: Sequence[tuple[str, str]],
    papers: Mapping[str, Paper],
    declared: Mapping[str, Field],
    query: Query,
    find: str | None,
) -> Shown:
    passed, hidden, hidden_total = _filters.kept(papers.values(), query.filters, find)
    shown = {paper["id"] for paper in passed}
    return Shown(
        papers=_filters.ordered(passed, query.sort, query.desc),
        edges=[each for each in dict.fromkeys(links) if shown.issuperset(each)],
        hidden=hidden,
        hidden_total=hidden_total,
        fields=list(declared.values()),
    )


def surrounding(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    links: Sequence[tuple[str, str]],
    papers: Mapping[str, Paper],
    declared: Mapping[str, Field],
    query: Query,
    find: str | None,
    ask: _around.Asked,
) -> Shown:
    edges = [each for each in dict.fromkeys(links) if each[0] != each[1]]
    names = _around.around(papers, edges, ask)
    chosen = [papers[name] for name in ask.chosen if name in papers]
    linked = [papers[name] for name in names[len(chosen) :]]
    passed, hidden, hidden_total = _filters.kept(linked, query.filters, find)
    kept = [*chosen, *passed]
    room = None if ask.limit is None else max(ask.limit, len(chosen))
    shown = kept[:room]
    counts = _around.link_counts(papers, edges)
    years = {paper["id"]: estimated(papers, edges, paper["id"]) for paper in shown}
    return Shown(
        papers=_filters.ordered(shown, query.sort, query.desc) if query.sorted else shown,
        edges=_around.touching(edges, ask, {paper["id"] for paper in shown}),
        hidden=hidden,
        hidden_total=hidden_total,
        fields=recounted(declared.values(), linked),
        around={
            "chosen": [paper["id"] for paper in chosen],
            "missing": [name for name in ask.chosen if name not in papers],
            "direction": ask.direction,
            "total": len(kept),
            "linked": len(names),
            "links": {paper["id"]: counts[paper["id"]] for paper in shown},
            "years": {name: found for name, found in years.items() if found},
        },
    )
