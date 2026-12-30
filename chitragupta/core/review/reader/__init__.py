"""`review reader`: what an agent found reading a draft as the reader on a card, checked and filed
beside what other cards' readers found. It starts no model and never changes the draft. The agent
hands its findings over in `reader.json` in the draft's dossier.
"""

import contextlib
from collections.abc import Iterator, Sequence
from functools import partial
from pathlib import Path
from typing import Literal

from chitragupta.core import _file_lock, events, results, review
from chitragupta.core.clock import utc_instant
from chitragupta.core.draft.dossier import READER_JSON
from chitragupta.core.envelope import Envelope
from chitragupta.core.policy import guard
from chitragupta.core.refusals import UsageRefused, WriterBusy
from chitragupta.core.review import _reader_report, _reader_run
from chitragupta.core.review._known import KnownWord, known
from chitragupta.core.review._paths import report_dir
from chitragupta.core.review.reader_of import reader_of
from chitragupta.core.review._reader_report import Held
from chitragupta.core.review._reader_settled import open_findings
from chitragupta.core.review._taught import Taught, before, nothing_taught, taught_by
from chitragupta.core.review.agenda import _accept
from chitragupta.core.review.handoff import read_draft, taken, waiting
from chitragupta.core.review.reader import _handover, _merge, _render
from chitragupta.core.review.reader._filing import (
    INVOCATION,
    Done,
    Filing,
    ReaderPayload,
    Work,
    accepted_now,
    held_report,
    payload_of,
    there,
)
from chitragupta.core.review.reader._handover import MAX_CORRECTIONS, MAX_FILE, MAX_WORDING
from chitragupta.core.review.reader._render import STALE, counts
from chitragupta.core.review.reader._shown import shown_now
from chitragupta.core.text_digest import digest

__all__ = [
    "STALE",
    "MAX_CORRECTIONS",
    "MAX_FILE",
    "MAX_WORDING",
    "BriefPayload",
    "ReaderPayload",
    "build_reader",
    "build_reader_brief",
    "counts",
    "open_findings",
    "shown_now",
]

# A run holds the lock while it renders its report, which LuaLaTeX can make many seconds.
WAIT_SECONDS = 60.0


class BriefPayload(Envelope, results.Noted):
    view: Literal["brief"]
    card: str
    text: str
    taught: Taught
    known: list[KnownWord]


@contextlib.contextmanager
def _locked(draft: Path) -> Iterator[None]:
    try:
        path = report_dir(draft) / f"{draft.stem}.reader.lock"
        with _file_lock.waited(path, WAIT_SECONDS):
            yield
    except _file_lock.Busy as busy:
        raise WriterBusy(
            "Another read of this draft is being filed. Nothing was taken in; run this again."
        ) from busy


def _take_in(card: str, alone: bool, filing: Filing) -> Done | None:
    draft = filing.draft
    with _locked(draft):
        if not waiting(draft, READER_JSON):
            return None
        # Each refusal here comes before the handoff is taken, and costs the agent nothing.
        at = _reader_report.now(draft)
        found = reader_of(card, draft).card
        review.require_own_report(draft, "reader")
        held = held_report(draft) or Held([], [], [])
        meant = partial(_handover.meant_for, card)
        asked = _handover.asked_of(taken(draft, READER_JSON, MAX_FILE, meant))
        reading = _handover.reading(asked, at, card, found, alone)
        mine = _reader_report.section_key(reading.part)
        read = {**_reader_run.last(draft), mine: utc_instant()}

        def work(accepted: set[str]) -> Work:
            gone = _merge.replaced(held, reading, at, accepted)
            filed = {mine: {"found": len(reading.findings), "replaced": gone}}
            return Work(_merge.merged(held, reading, at, accepted), read, filed)

        return filing.file(at, work)._replace(dropped=reading.dropped)


def _as_filed(draft: Path, card: str | None) -> Done:
    held = there(draft)
    if card is not None:
        barred = "this conversation may not save one for this draft"
        why = "none was waiting" if guard.files() else barred
        events.note(f"No {READER_JSON} was taken in: {why}. This is the report as filed.")
    at = _reader_report.now(draft)
    return Done(
        shown_now(held, at, accepted_now(_accept.load(draft)), _reader_run.last(draft)), [], {}
    )


@results.command(INVOCATION)
def build_reader(
    draft: Path,
    *,
    card: str | None = None,
    alone: bool = False,
    formats: Sequence[str] = review.FORMATS,
    envelope: Envelope,
    notes: list[str],
) -> ReaderPayload:
    path = review.reviewable(Path(draft))
    filing = Filing(path, envelope, notes, formats)
    takes = card is not None and guard.files() and waiting(path, READER_JSON)
    done = (_take_in(card, alone, filing) if takes else None) or _as_filed(path, card)
    return payload_of(filing, done)


@results.command(INVOCATION)
def build_reader_brief(
    draft: Path,
    *,
    card: str | None,
    alone: bool = False,
    brief: bool = True,  # pylint: disable=unused-argument
) -> BriefPayload:
    """The card with what earlier chapters taught and what its reader is known to know: what a
    reader starts from. `brief` is there for the recorded command.
    """
    if card is None:
        raise UsageRefused("--brief needs --card, the card to print.")
    path = review.reviewable(Path(draft))
    given = reader_of(card, path).text
    earlier = before(path)
    told = nothing_taught() if alone else taught_by(earlier)
    knows = known(path, card, earlier, alone)
    for note in dict.fromkeys([*told["notes"], *knows.notes]):
        events.note(note)
    return BriefPayload(
        view="brief",
        card=card,
        text=_render.brief(given, told, knows, alone, digest(read_draft(path)[1])),
        taught=told,
        known=knows.words,
    )
