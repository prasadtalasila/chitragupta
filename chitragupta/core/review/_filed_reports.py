"""Reading a filed report: what it holds, and whether it is current."""

import json
from pathlib import Path
from typing import Literal

from chitragupta.core import review
from chitragupta.core.text_digest import file_digest

ReportState = Literal["missing", "current", "stale"]


def filed(draft: Path, aid: str) -> dict | None:
    """None when absent, unreadable, or filed for another draft of the same stem."""
    path = review.report_path(draft, aid, "json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and review.filed_for(draft, data) else None


def older_than_draft(draft: Path, data: object, path: Path) -> bool:
    """By the digest the report recorded of the draft it read; by file time where it has none."""
    recorded = data.get("draft_digest") if isinstance(data, dict) else None
    if isinstance(recorded, str):
        return recorded != file_digest(draft)
    return path.stat().st_mtime_ns < draft.stat().st_mtime_ns


def report_state(
    draft: Path, aid: str, filed_report: dict | None, ids: set[str] | None = None
) -> ReportState:
    """`filed_report` is what `filed(draft, aid)` read, so the state and its content agree. `ids`
    are the draft's own: a report lacking one is stale however new it is.
    """
    if filed_report is None:
        return "missing"
    if ids is not None and not ids <= by_id(filed_report.get("findings")).keys():
        return "stale"
    path = review.report_path(draft, aid, "json")
    return "stale" if older_than_draft(draft, filed_report, path) else "current"


def by_id(findings: object) -> dict[str, list[dict]]:
    """A row a filed report should not hold is left out."""
    found: dict[str, list[dict]] = {}
    for finding in findings if isinstance(findings, list) else []:
        if isinstance(finding, dict) and isinstance(finding.get("id"), str):
            found.setdefault(finding["id"], []).append(finding)
    return found
