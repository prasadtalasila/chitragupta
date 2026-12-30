"""The person's answer to a finding: the reader of this draft knows its term, or does not after all.
The word goes into the draft's own `scope.md`; no card is changed.
"""

import re
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import results, review
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier.known_words import forget_known, mark_known, named
from chitragupta.core.envelope import Envelope
from chitragupta.core.printable import printable
from chitragupta.core.profile.cards import reader_named
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.review import _reader_report, _reader_run
from chitragupta.core.review._reader_checks import GlossaryLine, ReaderFinding
from chitragupta.core.review._reader_report import Held, Part
from chitragupta.core.review._taught import before
from chitragupta.core.review.agenda import _accept
from chitragupta.core.review.reader._filing import INVOCATION, accepted_now, held_report, there
from chitragupta.core.review.reader._shown import Standing, shown_now


class Marked(TypedDict):
    card: str
    term: str
    # Whether the word was put among those the reader knows, or taken off.
    knows: bool
    # False when it was there already.
    changed: bool


class MarkedPayload(review.AidEnvelope, Standing, results.Noted):
    """The report as it stands once the word is marked, or taken off."""

    view: Literal["marked"]
    marked: Marked
    parts: list[Part]
    findings: list[ReaderFinding]
    glossary: list[GlossaryLine]


_ID = re.compile(r"[0-9a-f]{12}")


def chapter_title(draft: Path) -> str | None:
    """The draft's title in its book's outline; None in no book."""
    return before(draft).title


def _known_now(draft: Path, card: str, knows: str | None, forgets: str | None) -> Marked:
    if knows is not None:
        found = _pressable(there(draft), card, knows)
        term, beside = found["term"], found["sense"] is not None
        changed = mark_known(draft, card, term, found["place"], beside)
        return Marked(card=card, term=term, knows=True, changed=changed)
    held = held_report(draft) or Held([], [], [])
    pressed = next((f for f in held.findings if (f["card"], f["id"]) == (card, forgets)), None)
    if pressed and not _names_a_word(pressed):
        raise UsageRefused(
            f"The finding `{pressed['id']}` marks no word, so there is none to take back."
        )
    if pressed:
        term, other = pressed["term"], pressed["sense"] is not None
        only = pressed["place"] if other else None
    else:
        (term, other), only = named(forgets), None
    if not forget_known(draft, card, term, other, only):
        if _ID.fullmatch(forgets) and not pressed:
            raise NotFound(f"The report holds no finding `{forgets}` for `{card}`.")
        raise NotFound(
            f"`{printable(term)}` is not among the words {draft_relpath(draft)} says that "
            f"`{card}` knows. A word an earlier chapter marked is taken off there."
        )
    return Marked(card=card, term=term, knows=False, changed=True)


def _names_a_word(found: ReaderFinding) -> bool:
    return found["kind"] == "wording" and bool(found["term"])


def _pressable(held: Held, card: str, found_id: str) -> ReaderFinding:
    found = next((f for f in held.findings if (f["card"], f["id"]) == (card, found_id)), None)
    if found is None:
        raise NotFound(f"The report holds no finding `{printable(found_id)}` for `{card}`.")
    if not _names_a_word(found):
        raise UsageRefused("Only a wording finding about a term names a word a reader can know.")
    return found


@results.command(INVOCATION)
def build_reader_known(
    draft: Path,
    *,
    card: str | None,
    knows: str | None = None,
    forgets: str | None = None,
    alone: bool = False,
    formats: Sequence[str] = review.FORMATS,
    envelope: Envelope,
) -> MarkedPayload:
    """`knows`: a finding's id. `forgets`: a word as `scope.md` writes it, or a finding's id to take
    back what was marked on it. `alone` and `formats` belong to a reading, and are refused.
    """
    wrong = "--alone" if alone else "--formats" if tuple(formats) != tuple(review.FORMATS) else None
    if wrong:
        flag = "--forgets" if knows is None else "--knows"
        raise UsageRefused(f"{wrong} does not go with {flag}, which reads and renders nothing.")
    if card is None:
        raise UsageRefused("--knows and --forgets need --card, the card whose reader knows it.")
    path = review.reviewable(Path(draft))
    marked = _known_now(path, reader_named(card), knows, forgets)
    at, held = _reader_report.now(path), held_report(path) or Held([], [], [])
    accepted = accepted_now(_accept.load(path))
    shown = shown_now(held, at, accepted, _reader_run.last(path))
    base = review.envelope(path, "reader", envelope["command"])
    return review.placed(envelope, {**base, "view": "marked", "marked": marked, **shown})
