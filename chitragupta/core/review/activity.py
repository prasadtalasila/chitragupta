"""`review activity`: one row per draft, for a person returning after weeks
away (#1452). Every row is derived on the call from files on disk, so it is
read-only and takes no lock. Not a review aid: it files no report, so it is
not in `review.AIDS`."""

import re
from datetime import date
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import config, events, results
from chitragupta.core.draft.dossier import REVISIONS_MD, DossierEntry, build_dossier_list
from chitragupta.core.draft.dossier._steps import steps_entry
from chitragupta.core.draft.dossier._status_entries import StepsEntry
from chitragupta.core.draft.draft_diff._revlog import entries
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review._report_files import ReportFile, filed, report_files

ACTIVITY = Invocation(
    "review activity",
    Option("since", "--since"),
    Option("draft", "--draft"),
    Flag("stale", "--stale"),
    Option("limit", "--limit", kind="int", default=50),
)

_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


class LastChange(TypedDict):
    date: str | None
    source: Literal["revisions", "file"] | None


class ActivityRow(TypedDict):
    draft: str
    dossier: str
    title: str | None
    genre: str | None
    last_change: LastChange
    step: str | None
    step_label: str | None
    step_reason: str | None
    gate: Literal["pass", "fail"] | None
    gate_failures: int | None
    gate_problem: str | None
    open_items: int | None
    agenda_stale: bool
    reports: list[ReportFile]
    stale_reports: int


class ActivitySummary(TypedDict):
    shown: int
    with_stale: int
    gate_failing: int


class ActivityFilters(TypedDict):
    since: str | None
    draft: str | None
    stale: bool


class ReviewActivityPayload(Envelope, results.Noted):
    view: Literal["activity"]
    filters: ActivityFilters
    total: int
    truncated: bool
    summary: ActivitySummary
    rows: list[ActivityRow]


def _day(text: str | None) -> str | None:
    if text is None or not _DAY.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def _last_logged(dossier: Path) -> str | None:
    log = dossier / REVISIONS_MD
    if not log.is_file():
        return None
    days = [d for entry in entries(log.read_text(encoding="utf-8")) if (d := _day(entry.date))]
    return max(days, default=None)


# The draft's save day in local time, as revisions.md and --since count days.
def _saved_day(draft: Path) -> str | None:
    try:
        return date.fromtimestamp(draft.stat().st_mtime).isoformat()
    except OSError:
        return None


def _last_change(dossier: Path, draft: Path) -> LastChange:
    logged = _last_logged(dossier)
    saved = _saved_day(draft)
    if logged is None and saved is None:
        return LastChange(date=None, source=None)
    if saved is None or (logged is not None and logged >= saved):
        return LastChange(date=logged, source="revisions")
    return LastChange(date=saved, source="file")


def _gate(steps: StepsEntry) -> tuple[Literal["pass", "fail"] | None, int | None]:
    gate = steps["gate"]
    if gate is None or steps["gate_problem"]:
        return None, None
    return ("pass", 0) if gate["ok"] else ("fail", len({key["citekey"] for key in gate["unknown"]}))


def _row(entry: DossierEntry) -> ActivityRow:
    draft = config.PROJECT_ROOT / str(entry["draft"])
    dossier = config.DOSSIERS_DIR / entry["name"]
    steps = steps_entry(draft)
    stage = next((s for s in steps["stages"] if s["id"] == steps["current"]), None)
    finished = steps["known"] and steps["current"] is None
    gate, failures = _gate(steps)
    agenda = steps["agenda"]
    reports = [report for report in report_files(draft) if filed(report)]
    return ActivityRow(
        draft=str(entry["draft"]),
        dossier=entry["name"],
        title=entry["title"],
        genre=steps["genre"],
        last_change=_last_change(dossier, draft),
        step="done" if finished else steps["current"],
        step_label="Done" if finished else stage["label"] if stage else None,
        step_reason=steps["reason"],
        gate=gate,
        gate_failures=failures,
        gate_problem=steps["gate_problem"],
        open_items=None if agenda is None else len(agenda["items"]),
        agenda_stale=bool(agenda and agenda["older_than_draft"]),
        reports=reports,
        stale_reports=sum(1 for report in reports if report["stale"]),
    )


def _kept(row: ActivityRow, filters: ActivityFilters) -> bool:
    since, wanted = filters["since"], filters["draft"]
    if since and (row["last_change"]["date"] or "") < since:
        return False
    if wanted and wanted.casefold() not in row["dossier"].casefold():
        return False
    return not filters["stale"] or row["stale_reports"] > 0


def _order(row: ActivityRow) -> tuple[bool, str, str]:
    day = row["last_change"]["date"]
    return day is None, "" if day is None else _negated(day), row["dossier"]


def _negated(day: str) -> str:
    return "".join(chr(ord("9") - ord(c) + ord("0")) if c.isdigit() else c for c in day)


@results.command(ACTIVITY)
def build_activity(
    *,
    since: str | None = None,
    draft: str | None = None,
    stale: bool = False,
    limit: int = 50,
) -> ReviewActivityPayload:
    if since is not None and _day(since) is None:
        raise UsageRefused(f"--since takes a date as YYYY-MM-DD; got {since!r}.")
    if limit < 1:
        raise UsageRefused("--limit must be at least 1.")
    filters = ActivityFilters(since=since, draft=draft or None, stale=stale)
    listed = [entry for entry in build_dossier_list()["dossiers"] if entry["draft"]]
    if not listed:
        events.note("No drafts found, so there is no activity to show.")
    kept = sorted((row for row in map(_row, listed) if _kept(row, filters)), key=_order)
    rows = kept[:limit]
    return ReviewActivityPayload(
        view="activity",
        filters=filters,
        total=len(kept),
        truncated=len(kept) > len(rows),
        summary=ActivitySummary(
            shown=len(rows),
            with_stale=sum(1 for row in kept if row["stale_reports"]),
            gate_failing=sum(1 for row in kept if row["gate"] == "fail"),
        ),
        rows=rows,
    )
