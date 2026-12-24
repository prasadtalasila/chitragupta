"""`dossier stage`: the bookkeeping of a skeleton's two steps, so an agent has none to forget."""

from datetime import date
from pathlib import Path

from chitragupta.core import results
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import (
    SCOPE_MD,
    STEERING_MD,
    DossierError,
    dossier_dir,
    draft_relpath,
    recorded_genre,
)
from chitragupta.core.draft.dossier._create import _STEERING_TEMPLATE
from chitragupta.core.draft.dossier._points import LABELS
from chitragupta.core.draft.dossier._points_command import (
    PointEntry,
    PointsReport,
    points_report,
)
from chitragupta.core.draft.dossier._stage import (
    SKELETON_LABEL,
    Stage,
    check_genre,
    expandable,
    save_edited,
    set_stage,
    stage_of,
    take_labelled,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

SETTABLE = ("skeleton", "expanding")

_LABEL_OF = {kind: label for label, kind in LABELS.items()}


class DossierStagePayload(Envelope, results.Noted):
    """`stage` stays behind `asked` when the author has something to answer first: nothing was
    written, and `points` holds the questions. `recorded` are the lines added to `steering.md`.
    """

    draft: str
    asked: Stage
    was: Stage | None
    stage: Stage | None
    snapshot: str | None
    recorded: list[str]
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


def _check_points(report: PointsReport) -> None:
    if not any(entry["kind"] == "point" for entry in report["entries"]):
        raise DossierError(f"{report['draft']} holds no point. Nothing was written.")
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
        return take_labelled(draft, SKELETON_LABEL).path.name
    except BaseException:
        write_atomically(scope, before)
        raise


def _cut_line(entry: PointEntry) -> str:
    """No backtick and no `@`: a citekey in either reads as evidence about the paper, and only a
    point was turned down.
    """
    keys = f" (cited {', '.join(entry['citekeys'])})" if entry["citekeys"] else ""
    where = f" under {entry['section']}" if entry["section"] else ""
    said = f"- {_LABEL_OF[entry['kind']]}{where}: {entry['text']}{keys}"
    return said.replace("`", "").replace("@", "")


def _record_cuts(dossier: Path, cut: list[PointEntry]) -> list[str]:
    """A cut recorded before, by an expansion that was rolled back, is not recorded again."""
    steering = dossier / STEERING_MD
    text = steering.read_bytes().decode("utf-8") if steering.is_file() else _STEERING_TEMPLATE
    held = set(text.splitlines())
    fresh = [line for line in dict.fromkeys(map(_cut_line, cut)) if line not in held]
    if fresh:
        ending = "\r\n" if "\r\n" in text else "\n"
        heading = f"## Cut from the skeleton ({date.today().isoformat()})"
        block = [text.rstrip(), "", heading, "", *fresh, ""]
        write_atomically(steering, ending.join(block).encode("utf-8"))
    return fresh


def _to_expanding(draft: Path) -> tuple[str | None, list[str]]:
    stage, edited = expandable(draft)
    if edited and stage == "expanding":
        return edited.path.name, []
    report = points_report(draft)
    if not report["entries"]:
        raise DossierError(f"{report['draft']} holds no point. Nothing was written.")
    if report["uncertain"] or report["unparsed"]:
        return None, []
    recorded = _record_cuts(dossier_dir(draft), report["cut"])
    saved = save_edited(draft)
    set_stage(dossier_dir(draft), "expanding")
    return saved.path.name, recorded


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
            f"No dossier at {draft_relpath(dossier)}. Create one with `python -m "
            f"chitragupta.draft dossier init {draft} --genre <genre> --skeleton`."
        )
    was = stage_of(dossier)
    snapshot, recorded = (
        (_to_skeleton(path, was), []) if stage == "skeleton" else _to_expanding(path)
    )
    return DossierStagePayload(
        draft=draft_relpath(path),
        asked=stage,
        was=was,
        stage=stage_of(dossier),
        snapshot=snapshot,
        recorded=recorded,
        points=points_report(path),
    )


def dossier_stage_verdict(payload: DossierStagePayload) -> int:
    return 0 if payload["stage"] == payload["asked"] else 1
