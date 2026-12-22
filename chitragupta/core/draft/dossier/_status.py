"""`dossier status`: what a dossier holds, and whether the corpus has
moved since -- the report a person runs to find out what they have.

Depends on `_drift` for the `--json` path, never the reverse.
"""

import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import config, results
from chitragupta.core._journal import paths_in_flight
from chitragupta.core.draft.dossier._citekeys import cited_citekeys, declared_citekeys
from chitragupta.core.draft.dossier._versions_summary import VersionsSummary, versions_summary
from chitragupta.core.draft.dossier import (
    FILES,
    OUTLINE_MD,
    _resolve_dossier,
    digest,
    dossier_dir,
    draft_relpath,
    find_draft,
    known_citekeys,
    recorded_corpus,
)
from chitragupta.core.draft.dossier._draft_fingerprint import Staleness, staleness
from chitragupta.core.draft.dossier._drift import DriftEntry, drift, drift_all
from chitragupta.core.draft.dossier._outline import Outline, parse
from chitragupta.core.draft.dossier._outline_drift import OutlineDrift, declared_vs_actual
from chitragupta.core.draft.dossier._picks import PicksReport, picks_entry
from chitragupta.core.draft.dossier._retrieval import RevisionCost, retrieval_cost_by_revision
from chitragupta.core.draft.dossier._sections import Section, sections
from chitragupta.core.draft.dossier._status_entries import (
    DriftStatusEntry,
    FileEntry,
    FingerprintEntry,
    OutlineEntry,
    PicksEntry,
    RevisionEntry,
    StepsEntry,
    fingerprint_entry,
    outline_entry,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Positional
from chitragupta.core.refusals import UsageRefused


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
    # Not "outline_drift": too close to the `outline` field (derived
    # headings), when this is about the human-authored outline.md.
    declared_vs_actual: OutlineDrift | None = None
    picks: PicksEntry | None = None
    declared: Outline | None = None
    unfinished: list[str] = field(default_factory=list)

    @property
    def drifted(self) -> bool:
        return bool(self.recorded and self.current and self.recorded[1] != self.current[1])


_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def _count(text: str, shape: str) -> int:
    """How many entries a dossier file holds. Advisory, not exact."""
    body = _COMMENT.sub("", text)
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


def _in_flight(dossier: Path, draft: Path | None) -> list[str]:
    return paths_in_flight([] if draft is None else [draft], under=[dossier])


def unfinished_carries(draft: Path) -> list[str]:
    """The journals a carry or Undo left on `draft` or its dossier. Only
    reports: recovery runs at webapp start-up and inside carry and Undo."""
    draft = Path(os.path.abspath(draft))
    return _in_flight(dossier_dir(draft), draft)


def status(draft_or_dossier: Path) -> Status:
    """What this dossier holds, and whether the corpus has moved since.

    Never raises on a missing ledger or dossier: it must work on a
    machine holding only a restored backup.
    """
    path = Path(draft_or_dossier)
    if path.is_dir():
        dossier, draft = path, find_draft(path)
    else:
        dossier, draft = dossier_dir(path), (path if path.is_file() else None)

    report = Status(dossier=dossier, draft=draft, unfinished=_in_flight(dossier, draft))
    for name, shape in FILES.items():
        file_path = dossier / name
        if file_path.is_file():
            entries = _count(file_path.read_text(encoding="utf-8"), shape)
            report.files.append(FileStatus(name, True, max(entries, 0), shape))
        else:
            report.files.append(FileStatus(name, False, 0, shape))

    if draft is not None:
        report.outline = sections(draft.read_text(encoding="utf-8"))
        report.fingerprint = staleness(draft)
    # One parse: the segments already exclude boundary rows, so lifetime
    # totals are their sum (#515).
    report.revisions = retrieval_cost_by_revision(dossier)
    report.retrieval_calls = sum(segment.calls for segment in report.revisions)
    report.retrieval_chars = sum(segment.chars for segment in report.revisions)

    report.recorded = recorded_corpus(dossier)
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


class DossierStatusPayload(Envelope, results.Noted):
    """`drift`: `--all` (`Drift.as_dict()` each), or one draft under
    `--json` (that, then its `STATUS_FIELDS`); `status`: one draft as
    text; `no_dossier`: one draft with no dossier, in either mode's entry."""

    view: Literal["drift", "status", "no_dossier", "steps"]
    requested: str | None
    ledger: str
    dossiers_dir: str
    dossiers: list[DriftEntry | DriftStatusEntry | StatusEntry | StepsEntry]


# `--json` prints `{"dossiers": [...]}` alone: the rest is the text's.
NOT_YET_PRINTED = ("view", "requested", "ledger", "dossiers_dir")

# The `StatusEntry` keys one draft's `--json` entry appends to its drift
# report; the others are already there under the same names, and the
# drift's values win (`unconsidered` is its count, not the text's list).
STATUS_FIELDS = (
    "sections",
    "files",
    "versions",
    "retrieval_calls",
    "retrieval_chars",
    "revisions",
    "outline",
    "fingerprint",
    "picks",
    "unfinished_carries",
)


STATUS = Invocation(
    "draft dossier status",
    Positional("draft", kind="path"),
    Flag("all_dossiers", "--all"),
    Flag("steps", "--steps"),
)


@results.command(STATUS)
def build_dossier_status(
    draft: str | None = None,
    *,
    all_dossiers: bool = False,
    steps: bool = False,
    as_json: bool = False,
) -> DossierStatusPayload:
    """`as_json` prints the drift report, then `status()`'s fields the
    drift lacks; text reads `status()` alone. `steps` is one view for both."""
    if all_dossiers and steps:
        raise UsageRefused("--steps reads one draft, not --all.")
    if all_dossiers and draft:
        raise UsageRefused("Give a draft path or --all, not both.")
    if not all_dossiers and not draft:
        raise UsageRefused("Give a draft path, or --all for every dossier.")
    if all_dossiers:
        return _payload("drift", draft, [report.as_dict() for report in drift_all()])
    if steps:
        # Deferred: `_steps` builds on `status()` from this module.
        from chitragupta.core.draft.dossier._steps import steps_entry

        entry = steps_entry(Path(draft))
        return _payload(
            "steps" if _resolve_dossier(Path(draft)).is_dir() else "no_dossier", draft, [entry]
        )
    if as_json:
        entry = drift(_resolve_dossier(Path(draft))).as_dict()
        report = status(Path(draft))
        added = _status_entry(report)
        view = "drift" if report.dossier.is_dir() else "no_dossier"
        return _payload(view, draft, [entry | {key: added[key] for key in STATUS_FIELDS}])
    report = status(Path(draft))
    view = "status" if report.dossier.is_dir() else "no_dossier"
    return _payload(view, draft, [_status_entry(report)])


def dossier_status_verdict(payload: DossierStatusPayload) -> int:
    return 1 if payload["view"] == "no_dossier" else 0


def _payload(
    view: str,
    draft: str | None,
    dossiers: list[DriftEntry | DriftStatusEntry | StatusEntry | StepsEntry],
) -> DossierStatusPayload:
    return DossierStatusPayload(
        view=view,
        requested=draft,
        ledger=str(config.LEDGER_PATH),
        dossiers_dir=draft_relpath(config.DOSSIERS_DIR),
        dossiers=dossiers,
    )


def _status_entry(report: Status) -> StatusEntry:
    return StatusEntry(
        dossier=draft_relpath(report.dossier),
        draft=draft_relpath(report.draft) if report.draft is not None else None,
        sections=len(report.outline),
        files=[asdict(entry) for entry in report.files],
        versions=versions_summary(report.draft) if report.draft is not None else None,
        retrieval_calls=report.retrieval_calls,
        retrieval_chars=report.retrieval_chars,
        revisions=[asdict(segment) for segment in report.revisions],
        outline=outline_entry(report.declared_vs_actual),
        recorded=list(report.recorded) if report.recorded else None,
        current=list(report.current) if report.current else None,
        drifted=report.drifted,
        unconsidered=sorted(report.unconsidered),
        fingerprint=fingerprint_entry(report.fingerprint),
        picks=report.picks,
        unfinished_carries=report.unfinished,
    )
