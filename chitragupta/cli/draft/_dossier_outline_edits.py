"""`dossier rename-heading` and `drop-pick`'s parsers and text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.cli.draft._dossier_outline_parsers import DRAFT_PATH_HELP, JSON_HELP
from chitragupta.cli.draft._dossier_pick import add_pick_parser
from chitragupta.core.draft.dossier._outline_drop import (
    DossierDropPickPayload,
    build_dossier_drop_pick,
)
from chitragupta.core.draft.dossier._outline_rename import (
    DossierRenameHeadingPayload,
    build_dossier_rename_heading,
)
from chitragupta.core.refusals import Refusal

_DRY_RUN = "Dry run -- pass --apply to write.\n"


def add_outline_edit_parsers(sub) -> None:
    add_pick_parser(sub)
    p_rename = sub.add_parser(
        "rename-heading",
        help="Give an outline.md section the heading the draft has now (dry run unless --apply)",
    )
    p_rename.add_argument("draft", help=DRAFT_PATH_HELP)
    p_rename.add_argument("--from", dest="old", required=True, help="The heading in outline.md")
    p_rename.add_argument("--to", dest="new", required=True, help="The heading in the draft")
    p_rename.add_argument("--apply", action="store_true", help="Actually write")
    p_rename.add_argument("--json", action="store_true", help=JSON_HELP)
    p_drop = sub.add_parser(
        "drop-pick", help="Remove one pick from outline.md (dry run unless --apply)"
    )
    p_drop.add_argument("draft", help=DRAFT_PATH_HELP)
    p_drop.add_argument("--heading", required=True, help="The outline section the pick is under")
    p_drop.add_argument("--citekey", required=True, help="The paper the pick is from")
    p_drop.add_argument(
        "--digest", required=True, help="The pick's digest, as `dossier outline --json` gives it"
    )
    p_drop.add_argument("--apply", action="store_true", help="Actually write")
    p_drop.add_argument("--json", action="store_true", help=JSON_HELP)


def rename_heading_lines(payload: DossierRenameHeadingPayload) -> Iterator[Line]:
    verb = "Renamed" if payload["applied"] else "Would rename"
    yield out(f"{verb} in {payload['outline']}:\n")
    yield out(f"  from  {payload['old']}\n  to    {payload['new']}\n")
    if payload["figures"]:
        yield out(f"  and in evidence.md, on {payload['figures']} `figures (...):` line(s)\n")
    for left in payload["unplaced"]:
        yield out(f"  still to be placed: {left['path']}. The next rename or webapp start does.\n")
    if not payload["applied"]:
        yield out(_DRY_RUN)


def drop_pick_lines(payload: DossierDropPickPayload) -> Iterator[Line]:
    verb = "Removed" if payload["applied"] else "Would remove"
    yield out(f"{verb} from `{payload['heading']}` in {payload['outline']}:\n")
    yield out(f"  {payload['entry']}\n")
    if payload["label"]:
        yield out("  and its picks: label, which has no other pick\n")
    if payload["prunable"]:
        yield out(
            f"Nothing else uses {payload['citekey']}, so `dossier prune` can remove its "
            "evidence.md block.\n"
        )
    if not payload["applied"]:
        yield out(_DRY_RUN)


COMMANDS = {
    "rename-heading": Command(
        build_dossier_rename_heading,
        lambda a: build_dossier_rename_heading(a.draft, a.old, a.new, apply=a.apply),
        rename_heading_lines,
        {Refusal: ERROR},
    ),
    "drop-pick": Command(
        build_dossier_drop_pick,
        lambda a: build_dossier_drop_pick(a.draft, a.heading, a.citekey, a.digest, apply=a.apply),
        drop_pick_lines,
        {Refusal: ERROR},
    ),
}
