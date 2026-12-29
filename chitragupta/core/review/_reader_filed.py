"""A filed read-through as the lists of reports, the agenda and the checks take it in. `agenda`
reads this module, so it imports nothing of `agenda`.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.corpus import ledger
from chitragupta.core.draft import citation_gate
from chitragupta.core.mtime import iso_utc
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _reader_run
from chitragupta.core.review._handoff import read_draft
from chitragupta.core.review._reader_report import Now, cards_of, held, states


class Age(NamedTuple):
    # When any part is: the file is as new as its last read, and one read may cover one section.
    stale: bool
    # When the oldest part was read; None when no time is on record.
    read: str | None


def _utc(read: str) -> str | None:
    try:
        return iso_utc(datetime.fromisoformat(read).astimezone(UTC))
    except ValueError:
        return None


def age(draft: Path, report: Mapping) -> Age | None:
    """None when the report cannot say, and its file's time is all there is to go by."""
    parts = held(report).parts
    try:
        at = Now(draft, read_draft(draft)[1], set())
    except UsageRefused:
        return None
    if not parts:
        return None
    found = states(parts, cards_of(parts), at, _reader_run.last(draft))
    oldest = min((state["read"] for state in found if state["read"]), default=None)
    return Age(any(state["stale"] for state in found), _utc(oldest) if oldest else None)


def citable() -> set[str]:
    """Empty when the ledger cannot be read, which hides each finding that names a paper."""
    try:
        return citation_gate.citable()[0]
    except (ledger.StaleLedger, ledger.UnreadableLedger):
        return set()
