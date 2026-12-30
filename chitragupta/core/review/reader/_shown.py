"""A filed read-through as it is shown now: what is hidden, gone, settled and stale."""

from collections.abc import Mapping
from typing import TypedDict

from chitragupta.core import events
from chitragupta.core.review import _reader_report
from chitragupta.core.review._reader_checks import GlossaryLine, ReaderFinding
from chitragupta.core.review._reader_report import Held, Now, Part, ReaderState
from chitragupta.core.review._reader_settled import Settled, settled
from chitragupta.core.review._taught import Taught


class Standing(TypedDict):
    states: list[ReaderState]
    # A finding's id to why it is settled.
    settled: dict[str, Settled]
    # The ids of those whose place is not in the draft any more.
    gone: list[str]
    # Of the draft the findings' lines and spans are in.
    fingerprint: str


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
    # A chapter that cannot be read is said once, whatever could not be read of it.
    told = (at.known(part["card"], part["alone"]) for part in held.parts)
    for note in dict.fromkeys(note for each in told for note in each.notes):
        if note not in at.earlier["notes"]:
            events.note(note)
    named = _reader_report.named_in_ledger(held.findings, at)
    if hidden := len(held.findings) - len(named):
        events.note(_reader_report.unshown(hidden))
    findings, gone = _reader_report.standing(named, at)
    cards = _reader_report.cards_of([*held.parts, *findings], at.draft)
    here = [found for found in findings if found["id"] not in gone]
    return Shown(
        parts=held.parts,
        findings=findings,
        glossary=_reader_report.missing(held.glossary, at),
        states=_reader_report.states(held.parts, cards, at, read),
        settled=settled(held, here, cards, at, accepted),
        gone=list(gone),
        fingerprint=at.fingerprint,
    )
