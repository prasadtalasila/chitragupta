"""`dossier status`: what a dossier holds, and whether the corpus has moved since. Depends on
`_drift`, never the reverse.
"""

import os
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from chitragupta.core import config, results
from chitragupta.core.draft.dossier._versions_summary import versions_summary
from chitragupta.core.draft.dossier_files import (
    _resolve_dossier,
    dossier_dir,
    draft_relpath,
)
from chitragupta.core.draft.dossier._drift import DriftEntry, drift, drift_all
from chitragupta.core.draft.dossier._status_facts import Status, in_flight, status
from chitragupta.core.draft.dossier._status_entries import (
    DriftStatusEntry,
    StatusEntry,
    StepsEntry,
    fingerprint_entry,
    outline_entry,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Positional
from chitragupta.core.refusals import UsageRefused


def unfinished_carries(draft: Path) -> list[str]:
    """Only reports: recovery runs at webapp start-up and inside carry and Undo."""
    draft = Path(os.path.abspath(draft))
    return in_flight(dossier_dir(draft), draft)


class DossierStatusPayload(Envelope, results.Noted):
    """`drift`: `--all` (`Drift.as_dict()` each), or one draft under
    `--json` (that, then its `STATUS_FIELDS`); `status`: one draft as
    text; `no_dossier`: one draft with no dossier, in either mode's entry."""

    view: Literal["drift", "status", "no_dossier", "steps"]
    requested: str | None
    ledger: str
    dossiers_dir: str
    dossiers: list[DriftEntry | DriftStatusEntry | StatusEntry | StepsEntry]


# `--json` prints `{"dossiers": [...]}` alone.
NOT_YET_PRINTED = ("view", "requested", "ledger", "dossiers_dir")

# The `StatusEntry` keys one draft's `--json` entry appends to its drift report; on a shared name
# the drift's value wins.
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
    "stage",
    "heading_mismatches",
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
    """`as_json` prints the drift report, then `status()`'s fields the drift lacks; text reads
    `status()` alone. `steps` is one view for both.
    """
    if all_dossiers and steps:
        raise UsageRefused("--steps reads one draft, not --all.")
    if all_dossiers and draft:
        raise UsageRefused("Give a draft path or --all, not both.")
    if not all_dossiers and not draft:
        raise UsageRefused("Give a draft path, or --all for every dossier.")
    if all_dossiers:
        return _payload("drift", draft, [report.as_dict() for report in drift_all()])
    if steps:
        # Deferred for its cost: only `--steps` needs it.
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
        stage=report.stage,
        heading_mismatches=report.mismatches,
    )
