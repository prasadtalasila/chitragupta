"""What one `dossier status` entry holds, as `--json` prints it."""

from dataclasses import asdict
from typing import Literal, TypedDict

from chitragupta.core.draft.citation_gate import GateFile

from chitragupta.core.draft.dossier._draft_fingerprint import Staleness
from chitragupta.core.draft.dossier._drift import DriftEntry
from chitragupta.core.draft.dossier._heading_mismatch import HeadingMismatch
from chitragupta.core.draft.dossier._outline_drift import OutlineDrift
from chitragupta.core.draft.dossier._stage import Stage
from chitragupta.core.draft.dossier._versions_summary import VersionsSummary


class QueryEntry(TypedDict):
    heading: str
    query: str


class OutlineEntry(TypedDict):
    run: list[str]
    empty: list[QueryEntry]
    not_run: list[QueryEntry]
    extended: list[str]
    regrounded: list[str]


class FileEntry(TypedDict):
    name: str
    present: bool
    entries: int
    shape: Literal["prose", "blocks", "rows"]


class RevisionEntry(TypedDict):
    label: str
    calls: int
    chars: int


class FingerprintEntry(TypedDict):
    recorded_digest: str | None
    current_digest: str
    missing_evidence: list[str]
    orphaned_evidence: list[str]
    new_headings: list[str]
    stale_section_rows: list[str]
    desynced_math: list[str]


class OrphanEntry(TypedDict):
    heading: str
    citekey: str
    page: int | None


class PicksEntry(TypedDict):
    total: int
    sections: int
    orphaned: list[OrphanEntry]
    absent: list[str]


class DriftStatusEntry(DriftEntry):
    sections: int
    files: list[FileEntry]
    versions: VersionsSummary | None
    retrieval_calls: int
    retrieval_chars: int
    revisions: list[RevisionEntry]
    outline: OutlineEntry | None
    fingerprint: FingerprintEntry | None
    picks: PicksEntry | None
    unfinished_carries: list[str]
    stage: Stage | None
    heading_mismatches: list[HeadingMismatch]


class StatusEntry(TypedDict):
    dossier: str
    draft: str | None
    sections: int
    files: list[FileEntry]
    versions: VersionsSummary | None
    retrieval_calls: int
    retrieval_chars: int
    revisions: list[RevisionEntry]
    outline: OutlineEntry | None
    recorded: list[int | str] | None
    current: list[int | str] | None
    drifted: bool
    unconsidered: list[str]
    fingerprint: FingerprintEntry | None
    picks: PicksEntry | None
    unfinished_carries: list[str]
    stage: Stage | None
    heading_mismatches: list[HeadingMismatch]


TaskState = Literal["done", "pending", "not_used", "unrecorded", "unknown"]
StageState = Literal["done", "current", "pending", "not_used"]


class StepTask(TypedDict):
    id: str
    label: str
    state: TaskState
    commands: list[str]
    skill_steps: list[str]
    evidence: str


class StepStage(TypedDict):
    id: str
    label: str
    state: StageState
    commands: list[str]
    findings: int | None
    tasks: list[StepTask]
    filled: bool


class AgendaReading(TypedDict):
    # Every card whose reader found it.
    cards: list[str]
    term: str | None
    # "other": the reader knows the term, and it means something else here.
    sense: Literal["other"] | None
    quote: str
    why: str
    fix: str


# Copied unchanged from a filed `review agenda` item; tests/core/draft/test_dossier_steps.py pins
# the keys to the review layer's `AgendaItem`, which this layer may not import. `reading`: what its
# `detail` holds where a reader found it; null for any other class.
AgendaItemEntry = TypedDict(
    "AgendaItemEntry",
    {
        "id": str,
        "class": str,
        "section": str | None,
        "citekey": str | None,
        "unattended": bool,
        "summary": str,
        "reading": AgendaReading | None,
    },
)


class AgendaEntry(TypedDict):
    path: str
    filed_at: str
    older_than_draft: bool
    items: list[AgendaItemEntry]


NextRule = Literal[
    "scope",
    "skeleton-planned",
    "skeleton",
    "expanding",
    "unwritten",
    "gate",
    "unchecked",
    "unreviewed",
    "review-stale",
    "findings",
    "render",
    "library-changed",
    "done",
]


class NextEntry(TypedDict):
    rule: NextRule
    # Follows "Next: ".
    said: str
    evidence: str


class ReaderFacts(TypedDict):
    # The first line of what scope.md says of the draft's reader; null when it says nothing.
    reader: str | None
    # The card as recorded, which may be gone or broken since.
    card: str | None
    # How many words are marked as known under that card.
    known_words: int


class StepsEntry(ReaderFacts):
    draft: str | None
    title: str | None
    dossier: str
    genre: str | None
    known: bool
    reason: str | None
    dossier_missing: bool
    stages: list[StepStage]
    current: str | None
    drifted: bool
    gate: GateFile | None
    gate_problem: str | None
    agenda: AgendaEntry | None
    stage: Stage | None
    # Whether the skeleton the author approved is kept, to read or to roll back to.
    skeleton: bool
    language: str | None
    # What the draft calls its reference section, number and all: the heading a rewrite keeps.
    references_heading: str | None
    # None while the steps are not known.
    next: NextEntry | None


def outline_entry(drift_: OutlineDrift | None) -> OutlineEntry | None:
    if drift_ is None:
        return None
    sections_ = drift_.sections.values()
    return OutlineEntry(
        run=[query for section in sections_ for query in section.run],
        empty=[QueryEntry(heading=s.heading, query=q) for s in sections_ for q in s.run_empty],
        not_run=[QueryEntry(heading=s.heading, query=q) for s in sections_ for q in s.not_run],
        extended=list(drift_.extended),
        regrounded=list(drift_.regrounded),
    )


def fingerprint_entry(fingerprint: Staleness | None) -> FingerprintEntry | None:
    if fingerprint is None:
        return None
    return asdict(fingerprint)
