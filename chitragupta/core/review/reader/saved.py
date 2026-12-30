"""What a reading saved, from the filed report: anything can print what the command prints."""

from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from chitragupta.core import review
from chitragupta.core.clock import seconds_of
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.core.review import _reader_run
from chitragupta.core.review._run_record import run_path
from chitragupta.core.review.reader import build_reader, counts
from chitragupta.core.wording import counted


class Saved(NamedTuple):
    says: str
    # The card's findings that are open.
    open: int


def _cut_short(draft: Path, since: str) -> bool:
    """The report is written just before the record of when it was read."""
    report, run = review.report_path(draft, "reader", "json"), run_path(draft, "reader")
    if not report.is_file():
        return False
    wrote = report.stat().st_mtime
    recorded = run.stat().st_mtime if run.is_file() else 0.0
    return wrote > max(seconds_of(since), recorded)


def _says(draft: Path, card: str, latest: str, report: Mapping) -> str:
    found, replaced = _reader_run.filed(draft, card, latest) or (None, 0)
    said = "no findings" if found == 0 else counts(card, report)
    return f"Saved: {said}.{replaces(replaced, found)}"


def replaces(count: int, found: int | None) -> str:
    """What is said of the open findings a reading took the place of; empty for none."""
    again = " it did not find again" if found else ""
    return f" It replaces {counted(count, 'earlier one')}{again}." if count else ""


def saved_since(draft: Path, card: str, since: str) -> Saved | None:
    """`since`: an instant. None when no reading of `card` was filed after it."""
    if _cut_short(draft, since):
        raise Conflict("The filing of the reader report was cut short.")
    try:
        report = build_reader(draft)
    except NotFound:
        return None
    state = next((each for each in report["states"] if each["card"] == card), None)
    if state is None or state["latest"] is None or state["latest"] <= since:
        return None
    changed = " The draft changed since." if state["why"] == "draft" else ""
    shut = {*report["gone"], *report["settled"]}
    left = [f for f in report["findings"] if f["card"] == card and f["id"] not in shut]
    return Saved(_says(draft, card, state["latest"], report) + changed, len(left))
