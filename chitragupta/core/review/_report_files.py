"""A draft's review reports on disk, each marked stale when it is older than
the draft (#1452). Stale compares modification times, as Render's files do
(#1456): a report older than the draft's last save may describe text that is
gone."""

import glob
import re
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.mtime import iso_modified
from chitragupta.core.review._paths import report_dir

KINDS = (
    "agenda",
    "coverage",
    "provenance",
    "support",
    "synthesis",
    "uncited",
    "verbatim",
    "quotation",
)


class ReportFile(TypedDict):
    kind: str
    md: str | None
    json: str | None
    # The newer of the two files' mtimes, ISO 8601 UTC.
    modified: str | None
    stale: bool


def _report(folder: Path, stem: str, kind: str, draft_ns: int) -> ReportFile:
    md, data = folder / f"{stem}.{kind}.md", folder / f"{stem}.{kind}.json"
    found = [path for path in (md, data) if path.is_file()]
    newest = max((path.stat().st_mtime_ns for path in found), default=None)
    return ReportFile(
        kind=kind,
        md=draft_relpath(md) if md in found else None,
        json=draft_relpath(data) if data in found else None,
        modified=iso_modified(found),
        stale=newest is not None and newest < draft_ns,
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
    draft_ns = draft.stat().st_mtime_ns
    return [_report(folder, draft.stem, kind, draft_ns) for kind in _kinds(folder, draft.stem)]


def filed(report: ReportFile) -> bool:
    return bool(report["md"] or report["json"])
