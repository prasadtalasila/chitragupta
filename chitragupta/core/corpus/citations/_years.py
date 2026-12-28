"""The year of a paper the network gives none, estimated from the papers it is linked to."""

import math
from collections.abc import Mapping, Sequence
from typing import TypedDict

from chitragupta.core.corpus.citations._papers import Paper

YEAR = "year"


class YearRange(TypedDict):
    year: int  # where to place it
    after: int | None  # the newest dated paper it cites
    before: int | None  # the oldest dated paper that cites it


def estimated(
    papers: Mapping[str, Paper], edges: Sequence[tuple[str, str]], name: str
) -> YearRange | None:
    """None for a paper that has a year, or that no dated paper is linked to."""
    if YEAR in papers[name]["values"]:
        return None
    after = max(_years(papers, [cited for citing, cited in edges if citing == name]), default=None)
    before = min(_years(papers, [citing for citing, cited in edges if cited == name]), default=None)
    known = [year for year in (after, before) if year is not None]
    if not known:
        return None
    # A half year goes up, where round() would go to the even one.
    return {
        "year": math.floor(sum(known) / len(known) + 0.5),
        "after": after,
        "before": before,
    }


def _years(papers: Mapping[str, Paper], names: Sequence[str]) -> list[int]:
    found = [papers[name]["values"].get(YEAR) for name in names]
    return [int(year) for year in found if isinstance(year, (int, float))]
