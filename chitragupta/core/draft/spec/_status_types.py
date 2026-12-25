"""What `spec status` prints: one book's outline, its pipeline, or every book."""

from typing import Literal, TypedDict

from chitragupta.core import results
from chitragupta.core.draft.unit._commands import UnitStatusPayload
from chitragupta.core.envelope import Envelope


class MovedChapters(TypedDict):
    moved: list[str]
    gone: list[str]
    # Chapters whose part's id, heading or brief changed since the signed text: `unit accept`
    # refuses them until the outline is signed again.
    part_changed: list[str]


SpecState = Literal["signed", "unsigned", "changed"]


class SpecStatusPayload(Envelope, results.Noted):
    view: Literal["status"]
    spec: str
    title: str
    breakdown: dict[str, int]
    recorded: str | None
    digest: str
    chapters: MovedChapters | None
    state: SpecState


StopId = Literal["spec", "signoff_1", "chapters", "assemble", "signoff_2"]
StopState = Literal[
    "done",
    "problems",
    "pending",
    "changed",
    "current",
    "blocked",
    "ready",
    "assembled",
    "stale",
    "unrecorded",
]
BookState = Literal["signed", "unsigned", "changed", "problems"]


# `spec status --json`'s document inside `--pipeline`'s: its own name, since one schema may not
# define `SpecStatusPayload` twice.
SpecStatusPart = TypedDict("SpecStatusPart", SpecStatusPayload.__annotations__)


class PipelineStop(TypedDict):
    id: StopId
    label: str
    state: StopState
    detail: str | None


class SpecPipelinePayload(Envelope, results.Noted):
    view: Literal["pipeline"]
    book: str
    title: str | None
    spec: SpecStatusPart | None
    units: UnitStatusPayload | None
    stops: list[PipelineStop]
    current: StopId


class BookEntry(TypedDict):
    book: str
    title: str | None
    state: BookState


class SpecBooksPayload(Envelope, results.Noted):
    view: Literal["books"]
    books: list[BookEntry]
