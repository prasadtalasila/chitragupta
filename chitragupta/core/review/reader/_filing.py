"""The filed reader report: read, written, and given as a payload."""

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from chitragupta.core import events, results, review
from chitragupta.core.draft.dossier import READER_JSON, draft_relpath
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.review import _filed_reports, _reader_report, _reader_run
from chitragupta.core.review._reader_report import Held, Now, ReaderReport
from chitragupta.core.review.agenda import _accept
from chitragupta.core.review.reader import _render
from chitragupta.core.review.reader._shown import Shown, Standing, shown_now

INVOCATION = Invocation(
    "review reader",
    Positional("draft", kind="path"),
    Option("card", "--card"),
    Flag("alone", "--alone"),
    Flag("brief", "--brief"),
    Option("knows", "--knows"),
    Option("forgets", "--forgets"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
    slow=True,
)


class ReaderPayload(ReaderReport, Standing, results.Noted):
    # Why each finding or glossary line handed over just now was left out.
    dropped: list[str]
    # Of a reading taken in just now, what it found, and how many earlier findings that were open
    # it took the place of and did not find again. Null when none was taken in.
    found: int | None
    replaced: int | None
    written: dict[str, str]


class Done(NamedTuple):
    shown: Shown
    dropped: list[str]
    written: dict[str, str]
    found: int | None = None
    replaced: int | None = None


def held_report(draft: Path) -> Held | None:
    """A report nobody can read is never replaced: it holds every card's findings."""
    raw = _filed_reports.filed(draft, "reader")
    path = review.report_path(draft, "reader", "json")
    if raw is None and path.is_file() and review.filed_elsewhere(draft, path) is None:
        raise UsageRefused(f"{path} cannot be read. Mend or delete it, then run this again.")
    return None if raw is None else _reader_report.held(raw)


def accepted_now(source: _accept.AcceptedSource) -> set[str]:
    if source.reason:
        events.note(f"No finding shows as dismissed: {source.reason}")
    return _accept.accepted_ids(source)


class Work(NamedTuple):
    held: Held
    read: Mapping
    # The part just read, with what it found and took the place of.
    filed: Mapping[tuple, Mapping[str, int]]


class Filing(NamedTuple):
    draft: Path
    env: Envelope
    notes: list[str]
    formats: Sequence[str]

    def report(self, rows: Mapping) -> ReaderReport:
        base = review.envelope(self.draft, "reader", self.env["command"])
        kept = {name: rows[name] for name in Held._fields}
        return review.placed(self.env, {**base, "view": "report", **kept})

    def file(self, at: Now, work: Callable[[set[str]], Work]) -> Done:
        """A render takes seconds in which a person may dismiss or undo, so it runs with the
        record free, and the work starts again when the record changed under it.
        """
        said = len(self.notes)
        while True:
            del self.notes[said:]
            source = _accept.load(self.draft)
            accepted = accepted_now(source)
            held, read, filed = work(accepted)
            shown = shown_now(held, at, accepted, read)
            markdown = _render.render_markdown(self.report(shown), shown, datetime.now(UTC))
            written = review.write(self.draft, "reader", markdown, list(self.formats))
            with _accept.locked(self.draft):
                if _accept.load(self.draft) == source:
                    written["json"] = self._commit(held, at, shown, read, filed)
                    files = {fmt: str(path) for fmt, path in written.items()}
                    return Done(shown, [], files, **next(iter(filed.values())))

    def _commit(self, held: Held, at: Now, shown: Shown, read: Mapping, filed) -> Path:
        # An outline that cannot be read now shows no line, and loses none.
        lines = held.glossary if at.earlier["notes"] else shown["glossary"]
        findings = _reader_report.standing(held.findings, at)[0]
        report = self.report(Held(held.parts, findings, lines)._asdict())
        path = review.write_json(self.draft, "reader", results.noted(report, self.notes))
        parts = {_reader_report.section_key(part) for part in held.parts}
        kept = {key: when for key, when in read.items() if key in parts}
        _reader_run.record(self.draft, kept, filed)
        return path


def there(draft: Path) -> Held:
    held = held_report(draft)
    if held is None:
        raise NotFound(
            f"No reader has read {draft_relpath(draft)} yet. A read-through hands its findings "
            f"over in {READER_JSON}; --help shows its shape."
        )
    return held


def payload_of(filing: Filing, done: Done) -> ReaderPayload:
    return ReaderPayload(
        **filing.report(done.shown),
        states=done.shown["states"],
        settled=done.shown["settled"],
        gone=done.shown["gone"],
        fingerprint=done.shown["fingerprint"],
        dropped=done.dropped,
        found=done.found,
        replaced=done.replaced,
        written=done.written,
    )
