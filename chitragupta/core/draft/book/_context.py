"""What every step shares: the book, where it builds, and what earlier
steps found for later ones."""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft.book._plan import Plan
from chitragupta.core.draft.book._status import Status
from chitragupta.core.draft.book._types import (
    AssembleStatus,
    BuiltChapter,
    Stage,
    StepId,
    StepState,
)


class Stop(Exception):
    """A step the run cannot go past. `stage` names the Book stage that fixes it."""

    def __init__(
        self, message: str, stage: Stage | None = None, lines: list[str] | None = None
    ) -> None:
        super().__init__(message)
        self.stage = stage
        self.lines = lines or []


@dataclass
class Outcome:
    state: StepState = "ok"
    summary: str = ""
    lines: list[str] = field(default_factory=list)


@dataclass
class Context:
    book: Path
    folder: Path
    plan: Plan
    author: str
    pdf: bool
    status: Status
    previous: AssembleStatus | None
    libraries: set[str] = field(default_factory=set)
    includes: set[str] = field(default_factory=set)
    fragments: dict[str, Path] = field(default_factory=dict)
    chapters: dict[str, BuiltChapter] = field(default_factory=dict)
    index_terms: bool = False
    skipped: set[StepId] = field(default_factory=set)
