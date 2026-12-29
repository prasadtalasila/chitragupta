"""A filed read-through as it is shown now: what is hidden, gone, settled and stale."""

from collections.abc import Mapping
from typing import Literal, TypedDict

from chitragupta.core import events
from chitragupta.core.review import _reader_report
from chitragupta.core.review._reader_checks import GlossaryLine, ReaderFinding
from chitragupta.core.review._reader_report import Held, Now, Part, ReaderState
from chitragupta.core.review._taught import Taught
from chitragupta.core.wording import counted


class Standing(TypedDict):
    states: list[ReaderState]
    # A finding's id to why it is settled.
    settled: dict[str, Literal["known", "dismissed"]]
    # The ids of those whose place is not in the draft any more.
    gone: list[str]


class Shown(Standing):
    parts: list[Part]
    findings: list[ReaderFinding]
    glossary: list[GlossaryLine]


def _told(earlier: Taught) -> None:
    for note in earlier["notes"]:
        events.note(note)
    if earlier["no_glossary"]:
        events.note(f"No glossary to take terms from: {', '.join(earlier['no_glossary'])}.")


def shown_now(held: Held, at: Now, accepted: set[str], read: Mapping) -> Shown:
    if held.glossary or not all(part["alone"] for part in held.parts):
        _told(at.earlier)
    named = _reader_report.named_in_ledger(held.findings, at)
    if hidden := len(held.findings) - len(named):
        verb = "is not shown: it names" if hidden == 1 else "are not shown: each names"
        events.note(f"{counted(hidden, 'finding')} {verb} a paper the ledger does not hold.")
    findings, gone = _reader_report.standing(named, at)
    cards = _reader_report.cards_of([*held.parts, *findings])
    here = [found for found in findings if found["id"] not in gone]
    return Shown(
        parts=held.parts,
        findings=findings,
        glossary=_reader_report.missing(held.glossary, at),
        states=_reader_report.states(held.parts, cards, at, read),
        settled=_reader_report.settled(here, cards, accepted),
        gone=list(gone),
    )
