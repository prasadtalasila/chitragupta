"""Why a section changed: `revisions.md` entries linked to a change report.

Entries dated on the baseline's day count as after it: a spurious entry costs a glance, a missing
one leaves a change unexplained.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from chitragupta.core.markup.structure import COMMENT
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._draft_fingerprint import recorded_draft_digest
from chitragupta.core.draft.draft_diff._compare import ChangeReport
from chitragupta.core.draft.spec import digest

_ENTRY_START = re.compile(r"^(#+\s*|-\s+)?(\d{4}-\d{2}-\d{2})\s*(?:--|—|-|:)?\s*(.*)$")

_SECTIONS_LINE = re.compile(r"^\s*Sections:\s*(.*)$")

# A template comment is guidance, never an entry, even if it shows a date.

_HEADING_NUMBER = re.compile(r"^\d+[a-z]?(\.\d+)*", re.IGNORECASE)

# A named removed section matches without an entry attaching anywhere.
_UNATTACHED_KINDS = ("unchanged", "removed")


@dataclass(frozen=True)
class LogEntry:
    date: str  # "YYYY-MM-DD"
    title: str
    # Its "Sections:" lines as written: a title may hold a comma, and only the report knows titles.
    sections: str = ""


def entries(revisions_md: str) -> list[LogEntry]:
    found: list[LogEntry] = []
    lines = COMMENT.sub("", revisions_md).splitlines()
    # A log written with dated headings may carry dated bullets in an entry's
    # body; only a log with no dated heading starts its entries with bullets.
    headed = any(
        (start := _ENTRY_START.match(line)) and start.group(1) and start.group(1).startswith("#")
        for line in lines
    )
    for line in lines:
        start = _ENTRY_START.match(line)
        if start and headed and (start.group(1) or "").startswith("-"):
            start = None
        if start:
            found.append(LogEntry(start.group(2), start.group(3).strip()))
        elif found and (named := _SECTIONS_LINE.match(line)):
            held = found[-1]
            found[-1] = replace(held, sections=", ".join(filter(None, (held.sections, named[1]))))
    return found


def section_names(raw: str, titles: Sequence[str]) -> list[str]:
    """`titles` found whole, longest first; what is left is split on commas."""
    known = sorted((title.strip() for title in titles), key=len, reverse=True)
    whole = "".join(f"{re.escape(title)}|" for title in known if title)
    name = re.compile(rf"\s*({whole}[^,]*?)\s*(?:,|$)", re.IGNORECASE)
    return [found for found in name.findall(raw) if found]


def _heading_number(text: str) -> str:
    number = _HEADING_NUMBER.match(text)
    return number.group(0).casefold() if number else ""


def _names(name: str, title: str) -> bool:
    if name.casefold() == title.strip().casefold():
        return True
    number = _heading_number(name.removeprefix("§").strip())
    return bool(number) and number == _heading_number(title)


def attach(report: ChangeReport, log: list[LogEntry], since: str) -> None:
    """A file baseline has no date (""), so nothing is attached."""
    if not since:
        return
    for entry in log:
        if entry.date < since:
            continue
        label = f"{entry.date} {entry.title}"
        report.log_entries.append(label)
        for name in section_names(entry.sections, [c.title for c in report.sections]):
            named = [c for c in report.sections if _names(name, c.title)]
            if not named and name not in report.unmatched_log_sections:
                report.unmatched_log_sections.append(name)
            for change in named:
                if change.kind not in _UNATTACHED_KINDS and label not in change.log:
                    change.log.append(label)


def hand_edited(draft: Path) -> bool:
    """False when never stamped: no baseline to tell edits apart."""
    recorded = recorded_draft_digest(dossier_dir(draft))
    return recorded is not None and recorded != digest(draft.read_text(encoding="utf-8"))
