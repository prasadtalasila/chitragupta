"""Which options a filed report was given that a run with the defaults would not repeat. Such a run
replaces the report, so a reader is told before one.
"""

from collections.abc import Callable

from chitragupta.core import overlap_index
from chitragupta.core.review.citation_coverage import DEFAULT_K


def _coverage(report: dict, recorded: list[str]) -> list[str]:
    # A search recorded since the report was filed is not an option it was given.
    own = any(query not in recorded for query in report["queries"])
    return (["query"] if own else []) + (["number of results"] if report["k"] != DEFAULT_K else [])


def _verbatim(report: dict, _: list[str]) -> list[str]:
    names = ["run length"] if report["min_run"] != overlap_index.DEFAULT_N else []
    names += ["gap"] if report.get("gap", 1) != 1 else []
    return names + (["limit"] if report["limit"] is not None else [])


_GIVEN: dict[str, Callable[[dict, list[str]], list[str]]] = {
    "coverage": _coverage,
    "verbatim": _verbatim,
    "uncited": lambda report, _: ["genre"] if report.get("genre_source") == "--genre" else [],
    "synthesis": lambda report, _: ["unit"] if report.get("unit_source") == "--unit" else [],
}


def chosen(aid: str, report: dict, recorded: list[str]) -> str | None:
    """`recorded`: the draft's own searches, which coverage runs by default. With none, every run
    needs a query, and nothing is said here.
    """
    if aid not in _GIVEN or (aid == "coverage" and not recorded):
        return None
    names = _GIVEN[aid](report, recorded)
    if not names:
        return None
    listed = " and ".join([", ".join(names[:-1]), names[-1]] if names[1:] else names)
    return f"Filed with a chosen {listed}. Another run uses the defaults unless you choose again."
