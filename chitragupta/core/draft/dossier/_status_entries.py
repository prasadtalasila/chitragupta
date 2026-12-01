"""What one `dossier status` entry holds, as `--json` prints it."""

from typing import Literal, TypedDict

from chitragupta.core.draft.dossier._drift import DriftEntry
from chitragupta.core.draft.dossier._versions import VersionsSummary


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


class DriftStatusEntry(DriftEntry):
    sections: int
    files: list[FileEntry]
    versions: VersionsSummary | None
    retrieval_calls: int
    retrieval_chars: int
    revisions: list[RevisionEntry]
    outline: OutlineEntry | None
    fingerprint: FingerprintEntry | None
