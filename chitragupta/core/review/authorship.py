"""Who wrote each unit of a draft. Reads the dossier's authorship record and writes nothing there. A
person reads it: no agenda, baseline or loop may act on it. Deterministic, no model.
"""

from collections.abc import Sequence
from pathlib import Path

from chitragupta.core import events, report_staging, results, review
from chitragupta.core.draft.authorship import Labelled, labelled
from chitragupta.core.draft.authorship._declared import AGENT
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _authorship_render
from chitragupta.core.review._authorship_render import AuthorRow, TintRange


class AuthorshipReport(review.AidEnvelope):
    rows: list[AuthorRow]
    units: int
    tint: list[TintRange]
    counted: str


class AuthorshipPayload(AuthorshipReport, results.Noted):
    written: dict[str, str]


INVOCATION = Invocation(
    "review authorship",
    Positional("draft", kind="path"),
    Flag("write", "--write"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
)


def _found(draft: Path) -> Labelled:
    notes: list[str] = []
    try:
        found = labelled(draft, notes)
    except UnicodeDecodeError as error:
        raise UsageRefused(
            f"{draft} is not readable UTF-8 text, so its words cannot be counted."
        ) from error
    if not set(found.labels.agents) - {AGENT}:
        notes.append(_authorship_render.NO_RUNS)
    if found.unrecorded and found.run_open:
        notes.append(_authorship_render.worded(_authorship_render.RUN_OPEN))
    for note in notes:
        events.note(note)
    return found


@results.command(INVOCATION)
@report_staging.files_a_report
def build_authorship(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    write: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> AuthorshipPayload:
    path = review.reviewable(draft)
    found = _found(path)
    command = envelope["command"]
    report = _authorship_render.payload(path, command, found)
    payload = review.placed(envelope, report)
    written = review.show_then_file(
        path,
        "authorship",
        payload,
        lambda: _authorship_render.render_markdown(report, command),
        formats,
        filing=write,
        notes=notes,
    )
    return AuthorshipPayload(**payload, written=written)
