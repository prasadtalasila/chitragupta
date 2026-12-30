"""A filed read-through as the lists of reports, the agenda and the checks take it in. `agenda`
reads this module, so it imports nothing of `agenda`.
"""

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.corpus import ledger
from chitragupta.core.draft import citation_gate
from chitragupta.core.mtime import iso_utc
from chitragupta.core.profile import Card
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _reader_run
from chitragupta.core.review.handoff import read_draft
from chitragupta.core.review._reader_checks import ReaderFinding, showable
from chitragupta.core.review._reader_settled import open_findings
from chitragupta.core.review._reader_report import (
    Cards,
    Now,
    Part,
    cards_of,
    held,
    states,
    unshown,
)
from chitragupta.core.text_digest import digest


class Age(NamedTuple):
    # When any part is: the file is as new as its last read, and one read may cover one section.
    stale: bool
    # When the oldest part was read; None when no time is on record.
    read: str | None
    # Changes when what the readers know does, here or in an earlier chapter.
    answers: str


def _answers(parts: list[Part], cards: Cards, at: Now) -> str:
    known = [at.known(part["card"], part["alone"]).words for part in parts]
    free = [[term.term for term in card.free] for card in cards.values() if isinstance(card, Card)]
    return digest(json.dumps([known, free]))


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
    cards = cards_of(parts, draft)
    found = states(parts, cards, at, _reader_run.last(draft))
    oldest = min((state["read"] for state in found if state["read"]), default=None)
    stale = any(state["stale"] for state in found)
    return Age(stale, _utc(oldest) if oldest else None, _answers(parts, cards, at))


def citable() -> tuple[set[str], bool]:
    """The ledger's keys, and whether it could be read. None when not, which hides each finding that
    names a paper.
    """
    try:
        return citation_gate.citable()[0], True
    except (ledger.StaleLedger, ledger.UnreadableLedger):
        return set(), False


def open_now(draft: Path, report: Mapping) -> tuple[list[ReaderFinding], str]:
    """The open findings, the dismissed ones among them, and what is said of those not shown."""
    keys, readable = citable()
    findings = held(report).findings
    hidden = sum(not showable(found, keys) for found in findings)
    return open_findings(draft, report, keys), unshown(hidden, readable)
