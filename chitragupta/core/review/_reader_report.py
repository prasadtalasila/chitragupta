"""A filed read-through, held against the draft, the cards and the earlier chapters as they are now.
`agenda` reads this module, so it imports nothing of `agenda`: the accepted ids are handed to it.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Literal, NamedTuple, TypedDict, get_args

from chitragupta.core import review
from chitragupta.core.draft import citation_gate, quotes
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.profile import Basis, Card, basis, changed, term_key
from chitragupta.core.profile.cards import NAME, usable
from chitragupta.core.refusals import NotFound, OutsideProject, UsageRefused
from chitragupta.core.review._claim_span import line_at, span_at
from chitragupta.core.review._named import LeftOut
from chitragupta.core.review._handoff import read_draft
from chitragupta.core.review._reader_checks import (
    KINDS,
    GlossaryLine,
    ReaderFinding,
    glossary_line,
    showable,
)
from chitragupta.core.review._reader_places import Layout, Span
from chitragupta.core.review._holds import holds
from chitragupta.core.review._taught import Taught, fingerprints, moved, taught
from chitragupta.core.text_digest import digest
from chitragupta.core.wording import counted, one_line


class Part(TypedDict):
    card: str
    # None for the whole draft.
    section: str | None
    # Which of the headings with that title, from 1.
    nth: int | None
    # Read as if it stood by itself, with nothing taught by earlier chapters.
    alone: bool
    # The draft's fingerprint when it was read.
    draft: str
    basis: Basis
    # Each earlier term's key and the fingerprint of what the chapters said of it.
    taught: dict[str, str]


Why = Literal["card gone", "card unreadable", "draft", "card", "earlier chapters"]


# Worked out on every read, never filed.
class ReaderState(TypedDict):
    """`read` is when the card's oldest part was read, which is the report's age; `latest` is when
    its newest was, which one section read again moves. Null when no time is on record.
    """

    card: str
    stale: bool
    why: Why | None
    read: str | None
    latest: str | None


class ReaderReport(review.AidEnvelope):
    view: Literal["report"]
    parts: list[Part]
    findings: list[ReaderFinding]
    glossary: list[GlossaryLine]


class Held(NamedTuple):
    """What a report holds, a damaged row left out."""

    parts: list[Part]
    findings: list[ReaderFinding]
    glossary: list[GlossaryLine]


_TEXT = (str, type(None))
_NTH = (int, type(None))
_PART = {
    "card": str,
    "section": _TEXT,
    "nth": _NTH,
    "alone": bool,
    "draft": str,
    "basis": dict,
    "taught": dict,
}
_LISTS = ("free", "remind", "explain")
_FINDING = {
    "id": str,
    "kind": str,
    "card": str,
    "section": _TEXT,
    "nth": _NTH,
    "line": int,
    "span": dict,
}
_FINDING |= {"place": str, "quote": str, "term": _TEXT, "rule": _TEXT, "why": str, "fix": str}
_LINE = dict.fromkeys(("term", "definition", "unit", "title", "sentence"), str)


def _rows(raw: Mapping, name: str, fields: dict) -> list[dict]:
    rows = raw.get(name)
    found = [row for row in rows if holds(row, fields)] if isinstance(rows, list) else []
    # A card's name is printed as it is, and a report may come from elsewhere.
    return [row for row in found if "card" not in fields or NAME.fullmatch(row["card"])]


def _based(part: dict) -> bool:
    found = part["basis"]
    return holds(found, {"text": str, **dict.fromkeys(_LISTS, list)}) and all(
        isinstance(key, str) for name in _LISTS for key in found[name]
    )


def section_key(row: Part | ReaderFinding) -> tuple[str, str | None, int | None]:
    return row["card"], row["section"], row["nth"]


def held(raw: Mapping) -> Held:
    return Held(
        [part for part in _rows(raw, "parts", _PART) if _based(part)],
        [found for found in _rows(raw, "findings", _FINDING) if found["kind"] in KINDS],
        _rows(raw, "glossary", _LINE),
    )


@dataclass(frozen=True)
class Now:
    draft: Path
    text: str
    citable: set[str]
    fingerprint: str = ""

    @cached_property
    def layout(self) -> Layout:
        return Layout(self.text, citation_gate.is_latex(self.draft))

    @cached_property
    def digest(self) -> str:
        return digest(self.text)

    @cached_property
    def earlier(self) -> Taught:
        return taught(self.draft)


def now(draft: Path) -> Now:
    data, text = read_draft(draft)
    return Now(draft, text, citation_gate.citable()[0], fingerprint([draft], {draft: data}))


def _spot(finding: ReaderFinding, layout: Layout) -> tuple[int, Span] | None:
    """The line of its quote, and the quote's place where that still reads as it did, worked out
    as when the finding was filed.
    """
    words = one_line(finding["place"])
    found = [
        (line_at(layout.text, span[0]), layout.place(*span))
        for span in quotes.find(layout.text, finding["quote"])
    ]
    whole = [each for each in found if one_line(layout.text[slice(*each[1])]) == words]
    return min(whole, key=lambda each: abs(each[0] - finding["line"]), default=None)


def standing(
    findings: Iterable[ReaderFinding], at: Now
) -> tuple[list[ReaderFinding], dict[str, None]]:
    """Each at its place in the draft as it is, and the ids of those whose place is gone."""
    shown, gone = [], {}
    for finding in findings:
        spot = _spot(finding, at.layout)
        if spot is None:
            gone[finding["id"]] = None
            shown.append(finding)
            continue
        line, place = spot
        span = span_at(at.text, *place)
        shown.append(ReaderFinding(**{**finding, "line": line, "span": span}))
    return shown, gone


def named_in_ledger(findings: Iterable[ReaderFinding], at: Now) -> list[ReaderFinding]:
    """The only ones to show. The rest stay filed: their paper may return."""
    return [finding for finding in findings if showable(finding, at.citable)]


def unshown(count: int, readable: bool = True) -> str:
    """What is said of `count` findings `named_in_ledger` left out; empty for none."""
    if not count:
        return ""
    verb = "is not shown: it names" if count == 1 else "are not shown: each names"
    why = " the ledger does not hold" if readable else ", and the ledger cannot be read"
    return f"{counted(count, 'finding')} {verb} a paper{why}."


Cards = dict[str, Card | Why]


def _card(name: str) -> Card | Why:
    try:
        return usable(name)[1]
    except NotFound:
        return "card gone"
    except (UsageRefused, OutsideProject, OSError):
        return "card unreadable"


def cards_of(rows: Iterable[Part | ReaderFinding]) -> Cards:
    return {name: _card(name) for name in dict.fromkeys(row["card"] for row in rows)}


def _why(part: Part, card: Card | Why, at: Now) -> Why | None:
    if not isinstance(card, Card):
        return card
    if part["draft"] != at.digest:
        return "draft"
    if changed(part["basis"], basis(card)):
        return "card"
    # What was read alone took nothing from the earlier chapters.
    if part["taught"] and moved(part["taught"], fingerprints(at.earlier)):
        return "earlier chapters"
    return None


def _state(name: str, parts: list[Part], cards: Cards, at: Now, read: Mapping) -> ReaderState:
    found = {_why(part, cards[name], at) for part in parts}
    why = next((each for each in get_args(Why) if each in found), None)
    times = [read[key] for part in parts if (key := section_key(part)) in read]
    return ReaderState(
        card=name,
        stale=why is not None,
        why=why,
        read=min(times, default=None),
        latest=max(times, default=None),
    )


def states(
    parts: list[Part], cards: Cards, at: Now, read: Mapping[tuple[str, str | None, int | None], str]
) -> list[ReaderState]:
    return [
        _state(name, [part for part in parts if part["card"] == name], cards, at, read)
        for name in dict.fromkeys(part["card"] for part in parts)
    ]


def _known(finding: ReaderFinding, card: Card | Why) -> bool:
    """The whole term, never a part of one. A correction is right or wrong for every reader, so
    what one of them knows settles none.
    """
    if finding["kind"] != "wording" or not finding["term"] or not isinstance(card, Card):
        return False
    return term_key(finding["term"]) in {term_key(each.term) for each in card.free}


def settled(
    findings: Iterable[ReaderFinding], cards: Cards, accepted: set[str]
) -> dict[str, Literal["known", "dismissed"]]:
    found = {f["id"]: "known" for f in findings if _known(f, cards[f["card"]])}
    return found | {f["id"]: "dismissed" for f in findings if f["id"] in accepted}


def missing(lines: Iterable[GlossaryLine], at: Now) -> list[GlossaryLine]:
    """Those whose chapter still explains the term and still lacks it in its glossary."""
    found = []
    for line in lines:
        try:
            found.append(glossary_line(line, at.earlier, at.citable))
        except LeftOut:
            continue
    return found


def open_findings(draft: Path, report: Mapping, citable: set[str]) -> list[ReaderFinding]:
    """Neither gone nor known to its reader. A dismissed one is still among them: the agenda sets
    those aside itself.
    """
    at = Now(Path(draft), read_draft(Path(draft))[1], citable)
    shown, gone = standing(named_in_ledger(held(report).findings, at), at)
    cards = cards_of(shown)
    return [f for f in shown if f["id"] not in gone and not _known(f, cards[f["card"]])]
