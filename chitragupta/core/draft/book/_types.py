"""The assembly's documents: `assemble-status.json`, the events its steps
emit and the payload `draft book assemble` returns. Standard library only."""

from typing import Annotated, Literal, TypedDict

from chitragupta.core import results
from chitragupta.core.envelope import Envelope

STATUS_FILE = "assemble-status.json"
STEP = "assemble_step"

StepId = Literal[
    "units",
    "registry",
    "back_matter",
    "fragments",
    "compose",
    "gate",
    "pdf",
    "split",
    "formats",
    "scans",
]
StepState = Literal["pending", "running", "ok", "warn", "failed", "skipped"]
RunState = Literal["running", "done", "blocked", "failed", "interrupted"]
Matter = Literal["front", "main", "appendices", "back"]
Stage = Literal["outline", "chapters"]
FileKind = Literal[
    "book_pdf",
    "book_tex",
    "book_md",
    "bibliography",
    "preamble",
    "copyright",
    "glossary",
    "notation",
    "solutions",
    "index",
    "fragment",
    "chapter_pdf",
    "chapter_md",
    "chapter_docx",
]

# Each step's title, and whether a failure stops the run.
STEPS: tuple[tuple[StepId, str, Literal["stops", "reports"]], ...] = (
    ("units", "Outline signed, every chapter accepted", "stops"),
    ("registry", "Registry check", "reports"),
    ("back_matter", "Registries and back matter", "stops"),
    ("fragments", "Chapter fragments", "stops"),
    ("compose", "Compose book.tex and book.md", "stops"),
    ("gate", "Gate on book.tex", "stops"),
    ("pdf", "Build the PDF and the index", "stops"),
    ("split", "Split the PDF for the Read page", "reports"),
    ("formats", "Chapter Markdown and Word", "reports"),
    ("scans", "Style check and verbatim scan", "reports"),
)


class AssembleOptions(TypedDict):
    author: str | None
    pdf: bool
    style: bool
    verbatim: bool


class AssembleStep(TypedDict):
    id: StepId
    number: int
    title: str
    rule: Literal["stops", "reports"]
    state: StepState
    summary: str
    lines: list[Annotated[str, results.PRE_RENDERED]]


class StoppedAt(TypedDict):
    step: StepId
    message: str
    stage: Stage | None


class BuiltFile(TypedDict):
    path: str
    kind: FileKind
    unit: str | None
    size: int
    modified: str


class BuiltChapter(TypedDict):
    id: str
    title: str
    matter: Matter
    part: str
    tex: str | None
    first_page: int | None
    last_page: int | None
    pdf: str | None
    md: str | None
    docx: str | None
    inputs: str
    rendered: str | None


class BuiltPdf(TypedDict):
    path: str
    pages: int | None


class AssembleStatus(TypedDict):
    book: str
    folder: str
    state: RunState
    started: str
    ended: str | None
    options: AssembleOptions
    steps: list[AssembleStep]
    stopped_at: StoppedAt | None
    files: list[BuiltFile]
    chapters: list[BuiltChapter]
    pdf: BuiltPdf | None


class AssemblePayload(Envelope, results.Noted, AssembleStatus):
    pass


class StepEvent(TypedDict):
    kind: Literal["assemble_step"]
    step: AssembleStep
