"""`dossier pick`'s parser and text."""

import argparse
from collections.abc import Callable, Iterator, Mapping
from typing import Any

from chitragupta.cli.draft import _dossier_lines
from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.cli.draft._dossier_outline_parsers import DRAFT_PATH_HELP, JSON_HELP
from chitragupta.core.draft.dossier._pick_command import (
    PickAddedDocument,
    PickTargetsDocument,
    build_dossier_pick,
)
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.refusals import Conflict, NotFound, Refusal, UsageRefused

_ERROR = ("[error] ", "stderr")


def add_pick_parser(sub) -> None:
    p_pick = sub.add_parser(
        "pick",
        help="Where a pick on a draft can go; with --apply, file a passage under a section "
        "of its outline.md",
    )
    p_pick.add_argument("draft", nargs="?", help=DRAFT_PATH_HELP)
    p_pick.add_argument("--heading", help="The outline section the passage is for")
    p_pick.add_argument("--citekey", help="The paper the passage is in")
    p_pick.add_argument("--passage", type=int, help="Its index, as `draft paper` prints it")
    p_pick.add_argument(
        "--digest", help="Its digest, or at least the first 8 digits `draft paper` prints"
    )
    p_pick.add_argument("--apply", action="store_true", help="Actually add the pick")
    p_pick.add_argument("--json", action="store_true", help=JSON_HELP)


def pick_lines(payload: PickTargetsDocument | PickAddedDocument) -> Iterator[Line]:
    if "entry" in payload:
        added: Any = payload
        place = f"§{added['section']} {added['heading']}"
        if not added["added"]:
            yield out(f"Already picked under §{added['section']}: nothing added.\n")
            return
        start = " (wrote the outline from the draft first)" if added["skeleton"] else ""
        yield out(f"Picked into {place} of {added['outline']}{start}:\n  {added['entry']}\n")
        return
    targets: Any = payload
    if targets["targets"] is not None:
        found = targets["targets"]
        yield out(f"{found['outline']}:\n")
        for section in found["sections"]:
            yield out(f"  {section['number']}. {section['heading']} ({section['picks']} picks)\n")
    if targets["would_add"] is not None:
        yield out(f"Would add:\n  {targets['would_add']}\n")
    for name in targets["undossiered"]:
        yield out(f"No dossier yet: {name}\n")


def render_pick(payload: PickTargetsDocument | PickAddedDocument) -> str:
    return stdout_of(pick_lines(payload))


BUILDS = {"pick": build_dossier_pick}  # pylint: disable=invalid-name
RENDERS = {"pick": render_pick}  # pylint: disable=invalid-name
LINES: dict[str, Callable[[Any], Iterator[_dossier_lines.Line]]] = {"pick": pick_lines}
ARGS: dict[str, Callable[[argparse.Namespace], Mapping[str, Any]]] = {
    "pick": lambda a: build_dossier_pick(
        a.draft, a.heading, a.citekey, a.passage, a.digest, apply=a.apply
    ),
}
NOT_YET_PRINTED: dict[str, tuple[str, ...]] = {}
REFUSALS: dict[str, dict[type[Refusal], tuple[str, str]]] = {
    "pick": {UsageRefused: _ERROR, NotFound: _ERROR, Conflict: _ERROR, DossierError: _ERROR},
}
