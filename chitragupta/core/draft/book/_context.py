"""What every step shares: the book, where it builds, and what earlier steps found for later."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from chitragupta.core.draft.book._plan import Plan
from chitragupta.core.draft.book._status import Status
from chitragupta.core.draft.book._types import (
    AssembleStatus,
    BuiltChapter,
    Stage,
    StepId,
    StepState,
)

# The review layer's `build_verbatim_scan`. The CLI passes it in: `core/draft` imports no review.
ScanVerbatim = Callable[[Path], Mapping[str, Any]]


class Stop(Exception):
    """`stage` names the Book stage that fixes it."""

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
    scan_verbatim: ScanVerbatim | None = None
    libraries: set[str] = field(default_factory=set)
    includes: set[str] = field(default_factory=set)
    fragments: dict[str, Path] = field(default_factory=dict)
    chapters: dict[str, BuiltChapter] = field(default_factory=dict)
    index_terms: bool = False
    cites: bool = False
    skipped: set[StepId] = field(default_factory=set)
