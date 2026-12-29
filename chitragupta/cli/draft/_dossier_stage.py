"""`dossier stage`'s parser and text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.cli.draft._dossier_outline_parsers import DRAFT_PATH_HELP, JSON_HELP
from chitragupta.cli.draft._dossier_points import add_points_parser, changes_lines, listed_count
from chitragupta.core.draft.dossier._stage_command import (
    SETTABLE,
    DossierStagePayload,
    build_dossier_stage,
)
from chitragupta.core.refusals import Refusal


def _add_stage_parser(sub) -> None:
    p_stage = sub.add_parser(
        "stage",
        help="Move a skeleton draft on: `skeleton` once its points are written, `expanding` "
        "before its prose is",
    )
    p_stage.add_argument("draft", help=DRAFT_PATH_HELP)
    p_stage.add_argument(
        "stage",
        choices=SETTABLE,
        help="skeleton: check the points and snapshot them. expanding: snapshot the author's "
        "version, then record what the author cut",
    )
    p_stage.add_argument("--json", action="store_true", help=JSON_HELP)


def add_skeleton_draft_parsers(sub) -> None:
    add_points_parser(sub)
    _add_stage_parser(sub)


def stage_lines(payload: DossierStagePayload) -> Iterator[Line]:
    points = payload["points"]
    if payload["stage"] != payload["asked"]:
        yield out(f"{payload['draft']} stays at {payload['stage']}. ")
        yield out(
            f"The author's version is saved as {payload['snapshot']}; nothing else changed.\n"
        )
        yield out("The author settles what is below first.\n")
    else:
        again = "already " if payload["was"] == payload["stage"] else ""
        yield out(f"{payload['draft']} is {again}at {payload['stage']}.\n")
        yield out(f"  snapshot {payload['snapshot']}, {listed_count(points)} entries\n")
    if payload["asked"] == "expanding":
        yield out(f"  {len(points['kept'])} kept, {len(points['moved'])} moved, ")
        yield out(f"{len(points['cut'])} cut, {len(points['new'])} new\n")
    if payload["recorded"]:
        yield out("  recorded in steering.md, never to be written again:\n")
    for line in payload["recorded"]:
        yield out(f"    {line}\n")
    if payload["withdrawn"]:
        yield out("  taken out of steering.md, since the point is back:\n")
    for line in payload["withdrawn"]:
        yield out(f"    {line}\n")
    yield from changes_lines(points)


COMMANDS = {
    "stage": Command(
        build_dossier_stage,
        lambda a: build_dossier_stage(a.draft, a.stage),
        stage_lines,
        {Refusal: ERROR},
    ),
}
