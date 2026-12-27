"""`figure list`: its parser and text."""

import argparse
from pathlib import Path

from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.figure._commands import BrokenInstall
from chitragupta.core.figure._list import DraftFigure, FigureListPayload, build_figure_list
from chitragupta.core.refusals import NotFound

BUILD = build_figure_list  # pylint: disable=invalid-name

CATCH = (NotFound, DossierError, BrokenInstall)


def add_parser(verbs) -> None:
    listing = verbs.add_parser(
        "list", help="a draft's figures, each with its house style's state and its picture"
    )
    listing.add_argument("draft", type=Path, help="Path to the draft")
    listing.add_argument("--json", action="store_true", help="print the result as JSON")


def _figure(figure: DraftFigure) -> str:
    where = "not in the draft" if figure["line"] is None else f"line {figure['line']}"
    lines = [f"  {figure['path']}  ({where})", f"      {figure['said']}"]
    if figure["look"]:
        lines.append(f"      Picture: {figure['look']}")
    return "\n".join(lines)


def render_text(payload: FigureListPayload) -> str:
    lines = [_figure(figure) for figure in payload["figures"]]
    lines += [
        f"  {missing['name']}  (line {missing['line']}): it has no .tex file"
        for missing in payload["missing"]
    ]
    conventions = f"Figure conventions: {payload['conventions']['said']}"
    head = f"Figures of {payload['draft']}:" if lines else f"No figures in {payload['draft']}."
    return "\n".join([head, *lines, conventions, ""])


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    return run_payload(
        "figure list",
        lambda: build_figure_list(args.draft),
        render_text,
        as_json=args.json,
        refusals=dict.fromkeys(CATCH, ("figure list: ", "stderr")),
        catch=CATCH,
    )
