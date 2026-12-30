"""`dossier stage`: the bookkeeping of a skeleton's two steps, so an agent has none to forget."""

from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core import results
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.journal import refuse_in_flight
from chitragupta.core.draft import authorship, citation_gate
from chitragupta.core.draft.dossier_files import (
    SCOPE_MD,
    STEERING_MD,
    DossierError,
    dossier_dir,
    draft_relpath,
)
from chitragupta.core.draft.scope_md import recorded_genre
from chitragupta.core.draft.dossier._points_command import (
    PointsReport,
    points_report,
)
from chitragupta.core.draft.dossier._runs import mark_run
from chitragupta.core.draft.dossier.session import run_session
from chitragupta.core.draft.dossier._stage_cuts import record_cuts
from chitragupta.core.draft.dossier._stage import (
    Stage,
    check_genre,
    expandable,
    save_edited,
    set_stage,
    stage_of,
    take_skeleton,
)
from chitragupta.core.draft.snapshots import SKELETON
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

SETTABLE = ("skeleton", "expanding")


class DossierStagePayload(Envelope, results.Noted):
    """`stage` stays behind `asked` when the author has something to answer first: `snapshot` then
    keeps the author's version, nothing else was written, and `points` holds the questions.
    `recorded` are the lines added to `steering.md`, and `withdrawn` those taken out of it, their
    points being back.
    """

    draft: str
    asked: Stage
    was: Stage | None
    stage: Stage | None
    snapshot: str | None
    recorded: list[str]
    withdrawn: list[str]
    points: PointsReport


STAGE = Invocation(
    "draft dossier stage",
    Positional("draft", kind="path"),
    Positional("stage"),
)


def _gate(draft: Path) -> None:
    known, unparsed, problem = citation_gate.citable()
    found = citation_gate.check_document(draft, known, unparsed)
    if not found.ok:
        keys = ", ".join(f"{key} (line {line})" for line, key in found.unknown)
        why = "" if known else f" {problem}"
        raise DossierError(
            f"The citation gate refuses {draft_relpath(draft)}: {keys}.{why} Nothing was written."
        )


def _no_point(report: PointsReport) -> DossierError:
    draft = report["draft"]
    return DossierError(
        f"{draft} holds no point. If its prose is written instead, `{prog_for('draft')} "
        f"dossier stamp {draft}` records it as a draft. Nothing was written."
    )


def _check_points(report: PointsReport) -> None:
    if not any(entry["kind"] == "point" for entry in report["entries"]):
        raise _no_point(report)
    problems = [
        f"line {one['line']} is neither a point nor a one-line entry" for one in report["unparsed"]
    ]
    for one in report["unsupported"]:
        entry, missing = one["entry"], ", ".join(one["missing"])
        problems.append(
            f"line {entry['line']} cites {missing}, which has no evidence.md block"
            if missing
            else f"line {entry['line']} has no source"
        )
    if problems:
        raise DossierError(f"{report['draft']}: {'; '.join(problems)}. Nothing was written.")


def _to_skeleton(draft: Path, was: Stage | None) -> str:
    """A new baseline would hide the author's cuts, so only a draft that never had one gets it."""
    if was not in (None, "skeleton-planned"):
        raise Conflict(
            f"{draft_relpath(draft)} is already at {was}. `dossier rollback` to a skeleton "
            "snapshot is the way back. Nothing was written."
        )
    dossier = dossier_dir(draft)
    check_genre(recorded_genre(dossier))
    _check_points(points_report(draft))
    _gate(draft)
    scope = dossier / SCOPE_MD
    before = scope.read_bytes()
    # The line first, so a rollback to this snapshot lands on a skeleton.
    set_stage(dossier, "skeleton")
    try:
        return take_skeleton(draft, SKELETON).path.name
    except BaseException:
        write_atomically(scope, before)
        raise


def _to_expanding(draft: Path) -> tuple[str, list[str], list[str]]:
    """The author's version is saved before anything else, a question included: settling one edits
    the draft.
    """
    stage, edited = expandable(draft)
    if edited and stage == "expanding":
        where = run_session()
        # A second start would record what this run has written so far as the person's.
        if not authorship.session_run_open(draft, where):
            mark_run(draft, "start", None, where)
        return edited.path.name, [], []
    report = points_report(draft)
    if not report["entries"]:
        raise _no_point(report)
    saved = save_edited(draft).path.name
    if report["uncertain"] or report["unparsed"]:
        return saved, [], []
    dossier = dossier_dir(draft)
    held = (dossier / SCOPE_MD).read_bytes()
    recorded, withdrawn = record_cuts(dossier, report, {dossier / SCOPE_MD: held})
    set_stage(dossier, "expanding", held)
    return saved, recorded, withdrawn


@results.command(STAGE)
def build_dossier_stage(draft: str, stage: str) -> DossierStagePayload:
    path = Path(draft)
    if stage not in SETTABLE:
        raise UsageRefused(f"The stage to set is one of {', '.join(SETTABLE)}, not {stage}.")
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    dossier = dossier_dir(path)
    if not (dossier / SCOPE_MD).is_file():
        raise NotFound(
            f"No dossier at {draft_relpath(dossier)}. Create one with "
            f"`{prog_for('draft')} dossier init {draft} --genre <genre> --skeleton`."
        )
    refuse_in_flight("The stage", [dossier / SCOPE_MD, dossier / STEERING_MD])
    was = stage_of(dossier)
    snapshot, recorded, withdrawn = (
        (_to_skeleton(path, was), [], []) if stage == "skeleton" else _to_expanding(path)
    )
    return DossierStagePayload(
        draft=draft_relpath(path),
        asked=stage,
        was=was,
        stage=stage_of(dossier),
        snapshot=snapshot,
        recorded=recorded,
        withdrawn=withdrawn,
        points=points_report(path),
    )


def dossier_stage_verdict(payload: DossierStagePayload) -> int:
    return 0 if payload["stage"] == payload["asked"] else 1
