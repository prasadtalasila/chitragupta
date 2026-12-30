"""`review reader`: what an agent found reading a draft as the reader on a card, checked and filed
beside what other cards' readers found. It starts no model and never changes the draft. The agent
hands its findings over in `reader.json` in the draft's dossier.
"""

import contextlib
from collections.abc import Callable, Iterator, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Literal, NamedTuple

from chitragupta.core import _file_lock, events, results, review
from chitragupta.core.clock import utc_instant
from chitragupta.core.draft.dossier import READER_JSON, draft_relpath
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.policy import guard
from chitragupta.core.profile.cards import usable
from chitragupta.core.refusals import NotFound, UsageRefused, WriterBusy
from chitragupta.core.review import _filed_reports, _reader_report, _reader_run
from chitragupta.core.review.handoff import read_draft, taken, waiting
from chitragupta.core.review._paths import report_dir
from chitragupta.core.review._reader_report import (
    Held,
    Now,
    ReaderReport,
    open_findings,
)
from chitragupta.core.review._taught import Taught, nothing_taught, taught
from chitragupta.core.review.agenda import _accept
from chitragupta.core.review.reader import _handover, _merge, _render
from chitragupta.core.review.reader._handover import MAX_CORRECTIONS, MAX_FILE, MAX_WORDING
from chitragupta.core.review.reader._render import STALE, counts
from chitragupta.core.review.reader._shown import Shown, Standing, shown_now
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


class ReaderPayload(ReaderReport, Standing, results.Noted):
    # Why each finding or glossary line handed over just now was left out.
    dropped: list[str]
    # Of a reading taken in just now that found nothing: the open findings it took the place of.
    replaced: int | None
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
    replaced: int | None = None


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


def _accepted(source: _accept.AcceptedSource) -> set[str]:
    if source.reason:
        events.note(f"No finding shows as dismissed: {source.reason}")
    return _accept.accepted_ids(source)


class _Work(NamedTuple):
    held: Held
    # Each finding whose id changes, and its new one.
    ids: Mapping[str, str]
    read: Mapping
    replaced: Mapping


class _Filing(NamedTuple):
    draft: Path
    env: Envelope
    notes: list[str]
    formats: Sequence[str]

    def report(self, rows: Mapping) -> ReaderReport:
        base = review.envelope(self.draft, "reader", self.env["command"])
        kept = {name: rows[name] for name in Held._fields}
        return review.placed(self.env, {**base, "view": "report", **kept})

    def file(self, at: Now, work: Callable[[set[str]], _Work]) -> _Done:
        """A render takes seconds in which a person may dismiss or undo, so it runs with the
        record free, and the work starts again when the record changed under it.
        """
        said = len(self.notes)
        while True:
            del self.notes[said:]
            source = _accept.load(self.draft)
            accepted = _accepted(source)
            held, ids, read, replaced = work(accepted)
            shown = shown_now(held, at, accepted | {ids[i] for i in accepted if i in ids}, read)
            markdown = _render.render_markdown(self.report(shown), shown)
            written = review.write(self.draft, "reader", markdown, list(self.formats))
            with _accept.locked(self.draft):
                if _accept.load(self.draft) == source:
                    done = partial(self._commit, held, at, shown, read, replaced)
                    written["json"] = _accept.renamed(self.draft, ids, done)
                    files = {fmt: str(path) for fmt, path in written.items()}
                    return _Done(shown, [], files, *replaced.values())

    def _commit(self, held: Held, at: Now, shown: Shown, read: Mapping, replaced) -> Path:
        # An outline that cannot be read now shows no line, and loses none.
        lines = held.glossary if at.earlier["notes"] else shown["glossary"]
        findings = _reader_report.standing(held.findings, at)[0]
        report = self.report(Held(held.parts, findings, lines)._asdict())
        path = review.write_json(self.draft, "reader", results.noted(report, self.notes))
        parts = {_reader_report.section_key(part) for part in held.parts}
        kept = {key: when for key, when in read.items() if key in parts}
        _reader_run.record(self.draft, kept, replaced)
        return path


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
        meant = partial(_handover.meant_for, card)
        asked = _handover.asked_of(taken(draft, READER_JSON, MAX_FILE, meant))
        reading = _handover.reading(asked, at, card, found, alone)
        mine = _reader_report.section_key(reading.part)
        read = {**_reader_run.last(draft), mine: utc_instant()}

        def work(accepted: set[str]) -> _Work:
            replaced = {mine: _merge.replaced(held, reading, at, accepted)}
            return _Work(_merge.merged(held, reading, at, accepted), {}, read, replaced)

        return filing.file(at, work)._replace(dropped=reading.dropped)


def _move(card: str, to: str, filing: _Filing) -> _Done:
    draft = filing.draft
    if usable(to)[0].sample:
        raise UsageRefused(f"`{to}` is a sample; findings move to a copy of yours.")
    with _locked(draft):
        at = _reader_report.now(draft)
        merged, ids = _merge.moved(_there(draft), card, to)
        _accept.readable(draft)
        times = _reader_run.last(draft).items()
        read = {(to if name == card else name, *where): when for (name, *where), when in times}
        return filing.file(at, lambda _: _Work(merged, ids, read, {}))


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
        barred = "this conversation may not save one for this draft"
        why = "none was waiting" if guard.files() else barred
        events.note(f"No {READER_JSON} was taken in: {why}. This is the report as filed.")
    at = _reader_report.now(draft)
    return _Done(
        shown_now(held, at, _accepted(_accept.load(draft)), _reader_run.last(draft)), [], {}
    )


INVOCATION = Invocation(
    "review reader",
    Positional("draft", kind="path"),
    Option("card", "--card"),
    Flag("alone", "--alone"),
    Flag("brief", "--brief"),
    Option("move_to", "--move-to"),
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
        fingerprint=done.shown["fingerprint"],
        dropped=done.dropped,
        replaced=done.replaced,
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
        text=_render.brief(text, earlier, alone, digest(read_draft(path)[1])),
        taught=earlier,
    )
