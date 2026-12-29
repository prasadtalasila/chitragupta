"""`review reader`: what an agent found reading a draft as the reader on a card, checked and filed
beside what other cards' readers found. It starts no model and never changes the draft. The agent
hands its findings over in `reader.json` in the draft's dossier.
"""

import contextlib
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Literal, NamedTuple, TypedDict

from chitragupta.core import _file_lock, events, results, review
from chitragupta.core.clock import utc_now
from chitragupta.core.draft.dossier import READER_JSON, draft_relpath
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.policy import guard
from chitragupta.core.profile.cards import usable
from chitragupta.core.refusals import NotFound, UsageRefused, WriterBusy
from chitragupta.core.review import (
    _filed_reports,
    _reader_handover,
    _reader_merge,
    _reader_render,
    _reader_report,
    _reader_run,
)
from chitragupta.core.review._handoff import taken, waiting
from chitragupta.core.review._paths import report_dir
from chitragupta.core.review._reader_checks import GlossaryLine, ReaderFinding
from chitragupta.core.review._reader_handover import MAX_CORRECTIONS, MAX_FILE, MAX_WORDING
from chitragupta.core.review._reader_report import (
    Held,
    Now,
    Part,
    ReaderReport,
    ReaderState,
    open_findings,
)
from chitragupta.core.review._taught import Taught, nothing_taught, taught
from chitragupta.core.review.agenda import _accept

__all__ = [
    "MAX_CORRECTIONS",
    "MAX_FILE",
    "MAX_WORDING",
    "BriefPayload",
    "ReaderPayload",
    "build_reader",
    "build_reader_brief",
    "open_findings",
]

# A run holds the lock while it renders its report, which LuaLaTeX can make many seconds.
WAIT_SECONDS = 60.0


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


class ReaderPayload(ReaderReport, Standing, results.Noted):
    # Why each finding or glossary line handed over just now was left out.
    dropped: list[str]
    written: dict[str, str]


class BriefPayload(Envelope, results.Noted):
    view: Literal["brief"]
    card: str
    text: str
    taught: Taught


class _Done(NamedTuple):
    shown: Shown
    dropped: list[str]
    written: dict[str, str]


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


def _held(draft: Path) -> Held | None:
    """A report nobody can read is never replaced: it holds every card's findings."""
    raw = _filed_reports.filed(draft, "reader")
    path = review.report_path(draft, "reader", "json")
    if raw is None and path.is_file() and review.filed_elsewhere(draft, path) is None:
        raise UsageRefused(f"{path} cannot be read. Mend or delete it, then run this again.")
    return None if raw is None else _reader_report.held(raw)


def _accepted(draft: Path) -> set[str]:
    source = _accept.load(draft)
    if source.reason:
        events.note(f"No finding shows as dismissed: {source.reason}")
    return _accept.accepted_ids(source)


def _told(earlier: Taught) -> None:
    for note in earlier["notes"]:
        events.note(note)
    if earlier["no_glossary"]:
        events.note(f"No glossary to take terms from: {', '.join(earlier['no_glossary'])}.")


def _shown(held: Held, at: Now, accepted: set[str], read: Mapping) -> Shown:
    if held.glossary or not all(part["alone"] for part in held.parts):
        _told(at.earlier)
    findings, gone = _reader_report.standing(held.findings, at)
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


class _Filing(NamedTuple):
    draft: Path
    env: Envelope
    notes: list[str]
    formats: Sequence[str]

    def report(self, held: Held | Shown) -> ReaderReport:
        rows = held._asdict() if isinstance(held, Held) else held
        base = review.envelope(self.draft, "reader", self.env["command"])
        kept = {name: rows[name] for name in Held._fields}
        return review.placed(self.env, {**base, "view": "report", **kept})

    def file(self, held: Held, at: Now, accepted: set[str], read: Mapping) -> _Done:
        shown = _shown(held, at, accepted, read)
        # An outline that cannot be read now shows no line, and loses none.
        lines = held.glossary if at.earlier["notes"] else shown["glossary"]
        report = self.report(Held(held.parts, shown["findings"], lines))
        markdown = _reader_render.render_markdown(report, shown)
        written = review.file_report(
            self.draft, "reader", report, markdown, self.formats, self.notes
        )
        times = {(part["card"], part["section"]) for part in held.parts}
        _reader_run.record(self.draft, {key: when for key, when in read.items() if key in times})
        return _Done(shown, [], written)


def _take_in(card: str, alone: bool, filing: _Filing) -> _Done | None:
    draft = filing.draft
    with _locked(draft):
        if not waiting(draft, READER_JSON):
            return None
        # Each refusal here comes before the handoff is taken, and costs the agent nothing.
        at = _reader_report.now(draft)
        found = usable(card)[1]
        review.require_own_report(draft, "reader")
        held = _held(draft) or Held([], [], [])
        asked = _reader_handover.asked_of(taken(draft, READER_JSON, MAX_FILE))
        reading = _reader_handover.reading(asked, at, card, found, alone)
        accepted = _accepted(draft)
        merged = _reader_merge.merged(held, reading, at, accepted)
        read = {**_reader_run.last(draft), (card, reading.part["section"]): utc_now()}
        return filing.file(merged, at, accepted, read)._replace(dropped=reading.dropped)


def _move(card: str, to: str, filing: _Filing) -> _Done:
    draft = filing.draft
    if usable(to)[0].sample:
        raise UsageRefused(f"`{to}` is a sample; findings move to a copy of yours.")
    with _locked(draft):
        at = _reader_report.now(draft)
        merged, ids = _reader_merge.moved(_there(draft), card, to)
        times = _reader_run.last(draft).items()
        read = {(to if name == card else name, section): when for (name, section), when in times}
        return _accept.renamed(draft, ids, lambda: filing.file(merged, at, _accepted(draft), read))


def _there(draft: Path) -> Held:
    held = _held(draft)
    if held is None:
        raise NotFound(
            f"No reader has read {draft_relpath(draft)} yet. A read-through hands its findings "
            f"over in {READER_JSON}; --help shows its shape."
        )
    return held


def _as_filed(draft: Path, card: str | None) -> _Done:
    held = _there(draft)
    if card is not None:
        why = "none was waiting" if guard.files() else "this conversation may only read"
        events.note(f"No {READER_JSON} was taken in: {why}. This is the report as filed.")
    at = _reader_report.now(draft)
    return _Done(_shown(held, at, _accepted(draft), _reader_run.last(draft)), [], {})


INVOCATION = Invocation(
    "review reader",
    Positional("draft", kind="path"),
    Option("card", "--card"),
    Flag("alone", "--alone"),
    Flag("brief", "--brief"),
    Option("move_to", "--move-to", recorded=False),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
    slow=True,
)


@results.command(INVOCATION)
def build_reader(
    draft: Path,
    *,
    card: str | None = None,
    alone: bool = False,
    move_to: str | None = None,
    formats: Sequence[str] = review.FORMATS,
    envelope: Envelope,
    notes: list[str],
) -> ReaderPayload:
    path = review.reviewable(Path(draft))
    filing = _Filing(path, envelope, notes, formats)
    if move_to is not None:
        if card is None:
            raise UsageRefused("--move-to needs --card, the card whose findings move.")
        done = _move(card, move_to, filing)
    else:
        takes = card is not None and guard.files() and waiting(path, READER_JSON)
        done = (_take_in(card, alone, filing) if takes else None) or _as_filed(path, card)
    return ReaderPayload(
        **filing.report(done.shown),
        states=done.shown["states"],
        settled=done.shown["settled"],
        gone=done.shown["gone"],
        dropped=done.dropped,
        written=done.written,
    )


@results.command(INVOCATION)
def build_reader_brief(
    draft: Path,
    *,
    card: str | None,
    alone: bool = False,
    brief: bool = True,  # pylint: disable=unused-argument
) -> BriefPayload:
    """The card with what earlier chapters taught: what a reader starts from. `brief` is there for
    the recorded command.
    """
    if card is None:
        raise UsageRefused("--brief needs --card, the card to print.")
    path = review.reviewable(Path(draft))
    text = usable(card)[0].text
    earlier = nothing_taught() if alone else taught(path)
    for note in earlier["notes"]:
        events.note(note)
    return BriefPayload(
        view="brief",
        card=card,
        text=_reader_render.brief(text, earlier, alone),
        taught=earlier,
    )
