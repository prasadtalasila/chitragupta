"""What a filed `review figure` report counted."""

from pathlib import Path

from chitragupta.core import review
from chitragupta.core.review.results_view._phrases import joined
from chitragupta.core.review.figure_layout import figures_in
from chitragupta.core.wording import counted

_NO_VERDICT = "That is not a verdict on the figures."


def figures_changed(draft: Path) -> bool:
    """A figure edited after the report was filed: the draft's own age does not show it."""
    filed = (review.report_path(draft, "figure", fmt) for fmt in ("md", "json"))
    newest = max(path.stat().st_mtime_ns for path in filed if path.is_file())
    return any(path.stat().st_mtime_ns > newest for path in figures_in(draft))


def figure(report: dict, rows: list[dict]) -> str:
    count = len(report["figures"])
    if not count:
        return "No figure to check."
    unmeasured = sum(1 for each in report["figures"] if not each.get("geometry_checked"))
    if unmeasured == count:
        left = "Its layout was not measured." if count == 1 else "Their layout was not measured."
    else:
        left = f"The layout of {unmeasured} was not measured." if unmeasured else ""
    found = counted(len(rows), "finding") if rows else "no finding"
    return joined(
        f"{counted(count, 'figure')} checked: {found}.", left, "" if rows else _NO_VERDICT
    )
