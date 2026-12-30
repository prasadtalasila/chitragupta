"""What settles a finding: a person's dismissal, or a term its reader knows. `agenda` reads this
module, so it imports nothing of `agenda`: the accepted ids are handed to it.
"""

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core.profile import Card, term_key
from chitragupta.core.review._reader_checks import ReaderFinding
from chitragupta.core.review._reader_report import (
    Cards,
    Held,
    Now,
    Why,
    cards_of,
    held,
    named_in_ledger,
    section_key,
    standing,
)
from chitragupta.core.review.handoff import read_draft


# Worked out on every read, never filed.
class Settled(TypedDict):
    how: Literal["known", "dismissed"]
    # Whose list holds a known term: this draft's, an earlier chapter's or the card's. Null for a
    # dismissal.
    by: Literal["draft", "chapter", "card"] | None
    # That earlier chapter's title and draft; null for the others.
    title: str | None
    draft: str | None


_DISMISSED = Settled(how="dismissed", by=None, title=None, draft=None)


def _by(finding: ReaderFinding, card: Card | Why, at: Now, alone: bool) -> Settled | None:
    """The whole term, never a part of one. A correction is right or wrong for every reader, so
    what one of them knows settles none.
    """
    if finding["kind"] != "wording" or not finding["term"]:
        return None
    told = at.known(finding["card"], alone)
    if told.here(finding):
        return Settled(how="known", by="draft", title=None, draft=None)
    if since := told.since(finding):
        return Settled(how="known", by="chapter", title=since["title"], draft=since["draft"])
    # A card lists what a word usually means.
    listed = card.free if isinstance(card, Card) and finding["sense"] is None else ()
    if term_key(finding["term"]) in {term_key(each.term) for each in listed}:
        return Settled(how="known", by="card", title=None, draft=None)
    return None


def settled(
    rows: Held, findings: Iterable[ReaderFinding], cards: Cards, at: Now, accepted: set[str]
) -> dict[str, Settled]:
    """`findings`: those of `rows` that still have a place."""
    alone = {section_key(part): part["alone"] for part in rows.parts}
    found = {}
    for each in findings:
        by_itself = alone.get(section_key(each), False)
        why = (
            _DISMISSED if each["id"] in accepted else _by(each, cards[each["card"]], at, by_itself)
        )
        if why:
            found[each["id"]] = why
    return found


def open_findings(draft: Path, report: Mapping, citable: set[str]) -> list[ReaderFinding]:
    """Neither gone nor known to its reader. A dismissed one is still among them: the agenda sets
    those aside itself.
    """
    at, rows = Now(Path(draft), read_draft(Path(draft))[1], citable), held(report)
    shown, gone = standing(named_in_ledger(rows.findings, at), at)
    here = [found for found in shown if found["id"] not in gone]
    known_ = settled(rows, here, cards_of(here, at.draft), at, set())
    return [found for found in here if found["id"] not in known_]
