"""`assemble-status.json`: written whole after every step, so a page that
reloads, or a person with `cat`, sees where the assembly stands."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import get_args

from chitragupta.core import events
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.book._types import (
    STATUS_FILE,
    STEP,
    STEPS,
    AssembleOptions,
    AssembleStatus,
    AssembleStep,
    BuiltChapter,
    BuiltFile,
    RunState,
    StepId,
    StepState,
    StoppedAt,
)


def status_path(folder: Path) -> Path:
    return folder / STATUS_FILE


_ROWS = {"steps": AssembleStep, "files": BuiltFile, "chapters": BuiltChapter}


def _row(found: object, kind: type) -> bool:
    return isinstance(found, dict) and set(found) == set(kind.__annotations__)


def _shaped(found: object) -> bool:
    if not _row(found, AssembleStatus) or found["state"] not in get_args(RunState):
        return False
    for name, kind in _ROWS.items():
        if not isinstance(found[name], list) or not all(_row(each, kind) for each in found[name]):
            return False
    stopped = found["stopped_at"]
    if stopped is None:
        return True
    return _row(stopped, StoppedAt) and stopped["step"] in {step["id"] for step in found["steps"]}


def read_status(folder: Path) -> AssembleStatus | None:
    """None too for a file of another shape, so a damaged one reads as no assembly."""
    try:
        found = json.loads(status_path(folder).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return found if _shaped(found) else None


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _pending() -> list[AssembleStep]:
    return [
        AssembleStep(
            id=sid, number=number, title=title, rule=rule, state="pending", summary="", lines=[]
        )
        for number, (sid, title, rule) in enumerate(STEPS, 1)
    ]


class Status:
    """Every change is flushed and announced as an event."""

    def __init__(
        self,
        book: str,
        folder: Path,
        relative: str,
        options: AssembleOptions,
        previous: AssembleStatus | None = None,
    ) -> None:
        self.folder = folder
        kept = previous or {}
        self.doc = AssembleStatus(
            book=book,
            folder=relative,
            state="running",
            started=_now(),
            ended=None,
            options=options,
            steps=_pending(),
            stopped_at=None,
            files=kept.get("files", []),
            chapters=kept.get("chapters", []),
            pdf=kept.get("pdf"),
        )

    def step(self, step_id: StepId) -> AssembleStep:
        return next(each for each in self.doc["steps"] if each["id"] == step_id)

    def flush(self) -> None:
        write_atomically(status_path(self.folder), json.dumps(self.doc, indent=2) + "\n")

    def set_step(
        self, step_id: StepId, state: StepState, summary: str = "", lines: list[str] | None = None
    ) -> None:
        step = self.step(step_id)
        step["state"], step["summary"], step["lines"] = state, summary, lines or []
        self.flush()
        events.emit({"kind": STEP, "step": dict(step)})

    def end(self, state: RunState, stopped_at: StoppedAt | None = None) -> None:
        self.doc["state"], self.doc["stopped_at"], self.doc["ended"] = state, stopped_at, _now()
        self.flush()
