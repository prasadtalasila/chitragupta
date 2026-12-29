"""The verbatim scan's sentence. Its counts are bounded by the shortest run it looks for, by a
`--limit`, and by what it could read, so each bound that applied is said beside them.
"""

from chitragupta.core.review.results_view._phrases import joined, was
from chitragupta.core.review.verbatim_check._lexical_reach import LEXICAL_TIERS
from chitragupta.core.wording import counted


def verbatim(report: dict, rows: list[dict]) -> str:
    gaps = [each for each in report["tiers_not_run"] if isinstance(each, dict)]
    wording = [gap for gap in gaps if gap.get("tier") in LEXICAL_TIERS]
    limit = report["limit"]
    cut = limit is not None and len(rows) >= limit
    reworded = sum(1 for row in rows if row["tier"] == "embedding")
    looked = all(gap.get("partial") for gap in wording)
    return joined(
        _runs(report["min_run"], rows, "" if cut or not looked else _none(report)),
        "" if looked else "Copied words could not be looked for.",
        _reworded(reworded),
        _cut(limit) if cut else "",
        _covered(report["suppressed"]),
        "Some text could not be read, so copied words may be missing."
        if wording and looked
        else "",
        _reworded_gap([gap for gap in gaps if gap not in wording]),
    )


def _none(report: dict) -> str:
    """Never for a list that was cut or a scan that read nothing; and where the allowlist left a
    match out, none is only listed.
    """
    shared = "listed as shared" if report["suppressed"] else "shared"
    return f"No run of {report['min_run']} or more words is {shared} with a paper."


def _runs(least: int, rows: list[dict], none: str) -> str:
    near = sum(1 for row in rows if row["tier"] == "skip-gram")
    runs = near + sum(1 for row in rows if row["tier"] == "exact")
    what = f"of {least} or more words"
    if not runs:
        return none
    verb = "is" if runs == 1 else "are"
    return f"{counted(runs, 'run')} {what} {verb} shared with a paper{_changed(runs, near)}."


def _changed(runs: int, near: int) -> str:
    if not near:
        return ""
    if near < runs:
        return f", {near} of them not word for word"
    return ", but not word for word" if runs == 1 else ", none of them word for word"


def _reworded(count: int) -> str:
    if not count:
        return ""
    verb = "is" if count == 1 else "are"
    return (
        f"{counted(count, 'passage')} {verb} close in meaning to a paper; at most one is listed "
        "for each section."
    )


def _longest(limit: int) -> str:
    return "its longest finding" if limit == 1 else f"its {limit} longest findings"


def _cut(limit: int) -> str:
    if limit <= 0:
        return "The report was told to list nothing."
    return f"The report stops at {_longest(limit)}, so others may be missing."


def _covered(count: int) -> str:
    if not count:
        return ""
    matches, them = ("match", "it") if count == 1 else ("matches", "them")
    return (
        f"{count} {matches} {was(count)} left out: the allowlist or the project's declared "
        f"terms cover {them}."
    )


def _reworded_gap(gaps: list[dict]) -> str:
    if any(not gap.get("partial") for gap in gaps):
        return "Passages reworded from a paper were not looked for."
    earlier = next((gap for gap in gaps if gap.get("earlier")), None)
    return joined(
        "Not every cited paper and section was searched for reworded passages."
        if any(not gap.get("earlier") for gap in gaps)
        else "",
        _earlier(earlier.get("changed"), earlier.get("capped")) if earlier else "",
    )


def _earlier(changed: object, capped: object) -> str:
    kept = "Reworded passages are from an earlier run, kept where the draft's words are unchanged"
    if isinstance(changed, int) and changed:
        kept += f"; {changed} {was(changed)} left out since {'its' if changed == 1 else 'their'}"
        kept += " words changed"
    if isinstance(capped, int) and capped:
        return f"{kept}. That run stopped at {_longest(capped)}, so it may have missed others."
    return f"{kept}."
