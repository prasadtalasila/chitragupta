"""What `dossier status` and its genre steps are built from: a dossier's files, counted, and what
has moved since they were written.
"""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier._citekeys import cited_citekeys, declared_citekeys
from chitragupta.core.draft.dossier._draft_fingerprint import Staleness, staleness
from chitragupta.core.draft.dossier._drift import corpus_moved
from chitragupta.core.draft.dossier._heading_mismatch import HeadingMismatch, heading_mismatches
from chitragupta.core.draft.dossier._outline import Outline, parse
from chitragupta.core.draft.dossier._outline_drift import OutlineDrift, declared_vs_actual
from chitragupta.core.draft.dossier._picks import PicksReport, picks_entry
from chitragupta.core.draft.dossier._retrieval import RevisionCost, retrieval_cost_by_revision
from chitragupta.core.draft.dossier._sections import Section, sections
from chitragupta.core.draft.dossier._stage import Stage, stage_of
from chitragupta.core.draft.dossier._status_entries import PicksEntry
from chitragupta.core.draft.dossier_files import (
    FILES,
    OUTLINE_MD,
    digest,
    dossier_dir,
    find_draft,
    known_citekeys,
)
from chitragupta.core.draft.scope_md import recorded_corpus
from chitragupta.core.journal import paths_in_flight
from chitragupta.core.markup.structure import COMMENT


@dataclass
class FileStatus:
    name: str
    present: bool
    entries: int
    shape: str = "prose"


@dataclass
class Status:
    dossier: Path
    draft: Path | None
    files: list[FileStatus] = field(default_factory=list)
    outline: list[Section] = field(default_factory=list)
    recorded: tuple[int, str] | None = None
    current: tuple[int, str] | None = None
    unconsidered: set[str] = field(default_factory=set)
    retrieval_calls: int = 0
    retrieval_chars: int = 0
    revisions: list[RevisionCost] = field(default_factory=list)
    fingerprint: Staleness | None = None
    # About the human-authored outline.md; the `outline` field is the derived headings.
    declared_vs_actual: OutlineDrift | None = None
    picks: PicksEntry | None = None
    declared: Outline | None = None
    unfinished: list[str] = field(default_factory=list)
    stage: Stage | None = None
    mismatches: list[HeadingMismatch] = field(default_factory=list)

    @property
    def drifted(self) -> bool:
        return corpus_moved(self.recorded, self.current)


def _count(text: str, shape: str) -> int:
    """Advisory, not exact."""
    body = COMMENT.sub("", text)
    if shape == "blocks":
        return sum(1 for line in body.splitlines() if line.startswith("## "))
    if shape == "rows":
        return (
            sum(
                1
                for line in body.splitlines()
                if line.lstrip().startswith("|") and not set(line) <= set("|-: \t")
            )
            - 1
        )  # the header row, which every template ships with
    return sum(
        1 for line in body.splitlines() if line.strip() and not line.lstrip().startswith("#")
    )


def in_flight(dossier: Path, draft: Path | None) -> list[str]:
    return paths_in_flight([] if draft is None else [draft], under=[dossier])


def status(draft_or_dossier: Path) -> Status:
    """Never raises on a missing ledger or dossier: it must work on a machine holding only a
    restored backup.
    """
    path = Path(draft_or_dossier)
    if path.is_dir():
        dossier, draft = path, find_draft(path)
    else:
        dossier, draft = dossier_dir(path), (path if path.is_file() else None)

    report = Status(dossier=dossier, draft=draft, unfinished=in_flight(dossier, draft))
    for name, shape in FILES.items():
        file_path = dossier / name
        if file_path.is_file():
            entries = _count(file_path.read_text(encoding="utf-8"), shape)
            report.files.append(FileStatus(name, True, max(entries, 0), shape))
        else:
            report.files.append(FileStatus(name, False, 0, shape))

    if draft is not None:
        report.outline = sections(draft.read_text(encoding="utf-8"), latex=is_latex(draft))
        report.fingerprint = staleness(draft)
        report.mismatches = heading_mismatches(draft)
    # Boundary rows are already excluded, so lifetime totals are the sum of the segments.
    report.revisions = retrieval_cost_by_revision(dossier)
    report.retrieval_calls = sum(segment.calls for segment in report.revisions)
    report.retrieval_chars = sum(segment.chars for segment in report.revisions)

    report.recorded = recorded_corpus(dossier)
    report.stage = stage_of(dossier)
    _fill_outline(report, dossier, _fill_corpus_drift(report, dossier))
    return report


def _fill_outline(report: Status, dossier: Path, corpus_keys: set[str] | None) -> None:
    if not (dossier / OUTLINE_MD).is_file():
        return
    outline = parse((dossier / OUTLINE_MD).read_text(encoding="utf-8"))
    report.declared = outline
    report.declared_vs_actual = declared_vs_actual(dossier, outline)
    titles = [section.title for section in report.outline] if report.draft is not None else None
    report.picks = picks_entry(PicksReport(outline, titles), corpus_keys)


def _fill_corpus_drift(report: Status, dossier: Path) -> set[str] | None:
    corpus_keys = known_citekeys()
    if corpus_keys is not None:
        report.current = (len(corpus_keys), digest(corpus_keys))
        known = corpus_keys | declared_citekeys(dossier)
        report.unconsidered = corpus_keys - cited_citekeys(dossier, known)
    return corpus_keys
