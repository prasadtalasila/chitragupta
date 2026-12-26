"""`draft book assemble`: the ten steps in order. A step marked "stops" ends the run when it fails;
the rest report and go on. Writes no prose and edits no chapter.
"""

import contextlib
import os
import signal
import threading
from collections.abc import Iterator
from pathlib import Path

from chitragupta.core import _file_lock, config, events, results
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
from chitragupta.core.refusals import Refusal, WriterBusy
from chitragupta.core.tokens._run_mark import start_line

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
LOCK = "assemble.lock"


def _forwarding(outer: OnEvent) -> OnEvent:
    def forward(event: events.Event) -> None:
        if event.get("kind") in ("notice", STEP):
            outer(event)

    return forward


def _report(ctx: Context, step_id: StepId, outcome: Outcome) -> None:
    if ctx.chapters:
        ctx.status.doc["chapters"] = list(ctx.chapters.values())
    ctx.status.set_step(step_id, outcome.state, outcome.summary, outcome.lines)


def _attempt(ctx: Context, step_id: StepId) -> tuple[Outcome, Stop | None]:
    try:
        return _STEPS[step_id](ctx), None
    except Stop as stop:
        return Outcome("failed", str(stop), stop.lines), stop
    except Refusal as exc:
        stop = Stop((str(exc).splitlines() or [type(exc).__name__])[0])
        return Outcome("failed", str(stop)), stop
    except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        first = (str(exc).splitlines() or [""])[0]
        stop = Stop(f"{type(exc).__name__}: {first}" if first else type(exc).__name__)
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


@contextlib.contextmanager
def _one_run(folder: Path) -> Iterator[None]:
    try:
        with _file_lock.held(folder / LOCK):
            yield
    except _file_lock.Busy as exc:
        raise WriterBusy(
            "another assembly of this book is running; wait for it or stop it first."
        ) from exc


def _stop_on_sigterm(signum: int, frame: object) -> None:
    raise KeyboardInterrupt


@contextlib.contextmanager
def _terminating() -> Iterator[None]:
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    before = signal.signal(signal.SIGTERM, _stop_on_sigterm)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, before)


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
    tex = book_tex(path)
    folder = tex.parent
    start_line(tex, os.environ, config.PROJECT_ROOT, folder.name)
    options = AssembleOptions(author=author or None, pdf=pdf, style=style, verbatim=verbatim)
    previous = read_status(folder)
    status = Status(draft_relpath(path), folder, draft_relpath(folder), options, previous)
    ctx = Context(
        book=path,
        folder=folder,
        plan=plan,
        author=author or plan.author or "",
        pdf=pdf,
        status=status,
        previous=previous,
    )
    folder.mkdir(parents=True, exist_ok=True)
    with _one_run(folder), _terminating(), events.sink(_forwarding(on_event)):
        try:
            stopped = _steps(ctx)
            if ctx.chapters:
                status.doc["files"] = built_files(ctx)
        except KeyboardInterrupt:
            status.end("interrupted")
            raise
        except BaseException:
            status.end("failed")
            raise
    status.end(_state(stopped), stopped)
    return AssemblePayload(**status.doc)


def book_assemble_verdict(payload: AssemblePayload) -> int:
    return 0 if payload["state"] == "done" else 1
