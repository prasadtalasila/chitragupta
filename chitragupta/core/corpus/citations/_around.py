"""The papers around the ones an author chose, and the links that touch them."""

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, TypedDict, get_args

from chitragupta.core.corpus.citations._papers import Paper
from chitragupta.core.corpus.citations._years import YearRange
from chitragupta.core.refusals import UsageRefused

Direction = Literal["both", "cited-by", "cites"]
Edges = Sequence[tuple[str, str]]  # (citing, cited)


class Around(TypedDict):
    chosen: list[str]  # those the network has, in the order asked
    missing: list[str]  # asked for, not in the network
    direction: Direction
    total: int  # with the chosen, after every filter and before the limit
    linked: int  # with the chosen, before the filters
    links: dict[str, int]  # of each paper shown, in the whole network
    years: dict[str, YearRange]  # of each paper shown that has no year and a dated neighbour


@dataclass(frozen=True)
class Asked:
    chosen: tuple[str, ...]
    direction: Direction = "both"
    min_cited_by: int = 1
    min_cites: int = 1
    limit: int | None = None


def asked(  # pylint: disable=too-many-arguments
    chosen: Sequence[str],
    *,
    direction: str,
    min_cited_by: int,
    min_cites: int,
    limit: int | None,
    others: Mapping[str, bool],
) -> Asked | None:
    """`others` maps the flag of each view `--around` cannot join to whether it was given."""
    if not chosen:
        if (direction, min_cited_by, min_cites, limit) != ("both", 1, 1, None):
            raise UsageRefused(
                "--direction, --min-cited-by, --min-cites and --limit need --around."
            )
        return None
    for flag, given in others.items():
        if given:
            raise UsageRefused(f"Give --around or {flag}, not both.")
    if direction not in get_args(Direction):
        raise UsageRefused("--direction must be both, cited-by or cites.")
    counts = {"--min-cited-by": min_cited_by, "--min-cites": min_cites, "--limit": limit}
    for flag, count in counts.items():
        if count is not None and count < 1:
            raise UsageRefused(f"{flag} must be 1 or more.")
    return Asked(tuple(dict.fromkeys(chosen)), direction, min_cited_by, min_cites, limit)


def link_counts(papers: Iterable[str], edges: Edges) -> dict[str, int]:
    counts = dict.fromkeys(papers, 0)
    for citing, cited in edges:
        counts[citing] += 1
        counts[cited] += 1
    return counts


def around(papers: Mapping[str, Paper], edges: Edges, ask: Asked) -> list[str]:
    """The chosen papers, then those linked to them by most links, then by name, then by ID."""
    chosen = [name for name in ask.chosen if name in papers]
    counts = link_counts(papers, edges)
    least = {"cited-by": ask.min_cited_by, "cites": ask.min_cites}
    sides: dict[str, set[str]] = defaultdict(set)
    for side, paper in _neighbours(edges, set(chosen)):
        if ask.direction in ("both", side) and counts[paper] >= least[side]:
            sides[side].add(paper)
    linked = (sides["cited-by"] | sides["cites"]) - set(chosen)
    return chosen + sorted(
        linked, key=lambda name: (-counts[name], papers[name]["name"].casefold(), name)
    )


def _neighbours(edges: Edges, chosen: Collection[str]) -> Iterable[tuple[str, str]]:
    for citing, cited in edges:
        if cited in chosen:
            yield "cited-by", citing
        if citing in chosen:
            yield "cites", cited


def touching(edges: Edges, ask: Asked, shown: Collection[str]) -> list[tuple[str, str]]:
    chosen = set(ask.chosen)
    return [
        (citing, cited)
        for citing, cited in edges
        if citing in shown
        and cited in shown
        and (
            (ask.direction != "cites" and cited in chosen)
            or (ask.direction != "cited-by" and citing in chosen)
        )
    ]
