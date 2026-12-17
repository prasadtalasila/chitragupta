"""`draft book assemble`: the ten steps in order, each reported as it
finishes. A step marked "stops" ends the run when it fails; the rest
report and go on. Writes no prose and edits no chapter."""

import subprocess
from pathlib import Path

from chitragupta.core import events, results
from chitragupta.core.draft.book import (
    _compose,
    _formats,
    _fragments,
    _gate,
    _pdf,
    _registries,
    _scans,
    _split,
    _units,
)
from chitragupta.core.draft.book._context import Context, Outcome, Stop
from chitragupta.core.draft.book._files import built_files
from chitragupta.core.draft.book._plan import read_plan
from chitragupta.core.draft.book._status import Status, read_status
from chitragupta.core.draft.book._types import (
    STEP,
    STEPS,
    AssembleOptions,
    AssemblePayload,
    RunState,
    StepEvent,
    StepId,
    StoppedAt,
)
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.spec._pipeline import book_tex
from chitragupta.core.events import Interrupted, Notice, OnEvent, ignore
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import Refusal

AssembleEvent = Notice | StepEvent | Interrupted

ASSEMBLE = Invocation(
    "draft book assemble",
    Positional("book", kind="path"),
    Option("author", "--author"),
    Flag("pdf", "--no-pdf", negated=True),
    Flag("style", "--style"),
    Flag("verbatim", "--verbatim"),
)

_STEPS = {
    "units": _units.check,
    "registry": _registries.check,
    "back_matter": _registries.build_pages,
    "fragments": _fragments.convert_all,
    "compose": _compose.compose,
    "gate": _gate.gate,
    "pdf": _pdf.build,
    "split": _split.split,
    "formats": _formats.formats,
    "scans": _scans.scan,
}
_FAILURES = (Refusal, OSError, subprocess.SubprocessError)


def _forwarding(outer: OnEvent) -> OnEvent:
    def forward(event: events.Event) -> None:
        if event.get("kind") in ("notice", STEP):
            outer(event)

    return forward


def _report(ctx: Context, step_id: StepId, outcome: Outcome) -> None:
    ctx.status.doc["chapters"] = list(ctx.chapters.values())
    ctx.status.set_step(step_id, outcome.state, outcome.summary, outcome.lines)


def _attempt(ctx: Context, step_id: StepId) -> tuple[Outcome, Stop | None]:
    try:
        return _STEPS[step_id](ctx), None
    except Stop as stop:
        return Outcome("failed", str(stop), stop.lines), stop
    except _FAILURES as exc:
        stop = Stop((str(exc).splitlines() or [type(exc).__name__])[0])
        return Outcome("failed", str(stop)), stop


def _steps(ctx: Context) -> StoppedAt | None:
    for step_id, _, rule in STEPS:
        ctx.status.set_step(step_id, "running")
        outcome, stop = _attempt(ctx, step_id)
        _report(ctx, step_id, outcome)
        if stop is not None and rule == "stops":
            return StoppedAt(step=step_id, message=str(stop), stage=stop.stage)
    return None


def _state(stopped: StoppedAt | None) -> RunState:
    if stopped is None:
        return "done"
    return "blocked" if stopped["step"] == "units" else "failed"


@results.command(ASSEMBLE, events=AssembleEvent)
def build_book_assemble(
    book: str,
    *,
    author: str | None = None,
    pdf: bool = True,
    style: bool = False,
    verbatim: bool = False,
    on_event: OnEvent = ignore,
) -> AssemblePayload:
    path = Path(book)
    plan = read_plan(path)
    folder = book_tex(path).parent
    options = AssembleOptions(author=author or None, pdf=pdf, style=style, verbatim=verbatim)
    status = Status(draft_relpath(path), folder, draft_relpath(folder), options)
    ctx = Context(
        book=path,
        folder=folder,
        plan=plan,
        author=author or plan.author or "",
        pdf=pdf,
        status=status,
        previous=read_status(folder),
    )
    folder.mkdir(parents=True, exist_ok=True)
    with events.sink(_forwarding(on_event)):
        try:
            stopped = _steps(ctx)
        except KeyboardInterrupt:
            status.end("interrupted")
            raise
    status.doc["files"] = built_files(ctx)
    status.end(_state(stopped), stopped)
    return AssemblePayload(**status.doc)


def book_assemble_verdict(payload: AssemblePayload) -> int:
    return 0 if payload["state"] == "done" else 1
