"""A draft's review reports on disk, each marked stale when it is older than the draft: it may
describe text that is gone. A read-through has an age for each part, and is stale when any is.
"""

import glob
import re
from pathlib import Path
from typing import TypedDict

from chitragupta.core import review
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.mtime import iso_modified
from chitragupta.core.report_kinds import older_than_draft
from chitragupta.core.review import _filed_reports, _reader_filed
from chitragupta.core.review._paths import report_dir, report_name

KINDS = (
    "agenda",
    "coverage",
    "provenance",
    "support",
    "synthesis",
    "uncited",
    "verbatim",
    "quotation",
    "reader",
)


class ReportFile(TypedDict):
    kind: str
    md: str | None
    json: str | None
    # The newer of the two files' mtimes, ISO 8601 UTC.
    modified: str | None
    # When a reader report's oldest part was read, ISO 8601 UTC; null for any other report.
    read: str | None
    # Of a reader report: changes when a word is marked as known or taken off, here or in an
    # earlier chapter; null for any other report.
    answers: str | None
    stale: bool


def _report(folder: Path, draft: Path, kind: str) -> ReportFile:
    """The other file of the stem's report is not this draft's: neither of its files is listed."""
    md, data = (folder / report_name(draft, kind, suffix) for suffix in ("md", "json"))
    found = [path for path in (md, data) if path.is_file()]
    if review.filed_elsewhere(draft, data) is not None:
        found = []
    raw = _filed_reports.filed(draft, kind) if data in found and kind in review.AIDS else None
    age = _reader_filed.age(draft, raw) if kind == "reader" and raw is not None else None
    newest = max(found, key=lambda path: path.stat().st_mtime_ns, default=None)
    return ReportFile(
        kind=kind,
        md=draft_relpath(md) if md in found else None,
        json=draft_relpath(data) if data in found else None,
        modified=iso_modified(found),
        read=age.read if age else None,
        answers=age.answers if age else None,
        stale=age.stale
        if age
        else newest is not None and older_than_draft(draft, raw, newest),
    )


def _kinds(folder: Path, stem: str) -> list[str]:
    pattern = re.compile(rf"{re.escape(stem)}\.([^.]+)\.(?:md|json)")
    found = {
        m.group(1)
        for p in folder.glob(f"{glob.escape(stem)}.*")
        if (m := pattern.fullmatch(p.name))
    }
    return [*KINDS, *sorted(found - set(KINDS))]


def report_files(draft: Path) -> list[ReportFile]:
    folder = report_dir(draft)
    return [_report(folder, draft, kind) for kind in _kinds(folder, draft.stem)]


def filed(report: ReportFile) -> bool:
    return bool(report["md"] or report["json"])
