"""`figure look`: its parser and text."""

import argparse
import sys
from collections.abc import Mapping
from functools import partial
from pathlib import Path
from typing import Any

from chitragupta.core.figure._commands import (
    FigureHomeless,
    FigureToolMissing,
    FigureUnreadable,
    LookUnwritable,
)
from chitragupta.core.figure._look import look_lines
from chitragupta.core.figure._look_command import (
    RENDER_REFUSED,
    RENDERED,
    RENDERING,
    FigureLookPayload,
    build_figure_look,
)
from chitragupta.core.figure._look_draft import page_text
from chitragupta.core.refusals import Refusal, ToolMissing
from chitragupta.cli.draft.render import REFUSALS as RENDER_REFUSALS
from chitragupta.cli.draft.render import _build_parser as _render_parser

BUILD = build_figure_look  # pylint: disable=invalid-name

CATCH = (FigureUnreadable, FigureHomeless, FigureToolMissing, LookUnwritable)


def add_parser(verbs) -> None:
    figure_look = verbs.add_parser("look", help="see one figure as it will print")
    figure_look.add_argument("figure", type=Path, help="the figure's .tex file")
    figure_look.add_argument(
        "--draft",
        type=Path,
        help="also render this draft to pdf and picture the page that holds the figure",
    )
    figure_look.add_argument(
        "--output-dir",
        type=Path,
        help="write the look here instead of content/rendered/<mirrored path>; with --draft, "
        "the render too. Required for a figure outside content/drafts/. Confined to content/",
    )
    figure_look.add_argument("--json", action="store_true", help="print the result as JSON")


def _rendering(event: Mapping[str, Any]) -> None:
    # `--draft` has always gone through `draft render`'s parser, which reads a
    # path starting with "-" as a flag: its usage error or help ends the run here.
    elsewhere = [] if event["output_dir"] is None else ["--output-dir", event["output_dir"]]
    _render_parser().parse_args([event["draft"], "--format", "pdf", *elsewhere])


def _render_refused(event: Mapping[str, Any], as_json: bool = False) -> None:
    from chitragupta.cli._run import print_refusal

    refused = (ToolMissing if event["tool_missing"] else Refusal)(event["message"])
    # Under `--json` stdout is the document's alone: render's line goes to stderr.
    table = {cls: (prefix, "stderr") for cls, (prefix, _) in RENDER_REFUSALS.items()}
    print_refusal(refused, table if as_json else RENDER_REFUSALS)


def _rendered(event: Mapping[str, Any], as_json: bool = False) -> None:
    print(f"wrote    {event['pdf']}", file=sys.stderr if as_json else sys.stdout)


def _tail(payload: FigureLookPayload) -> str:
    figure = payload["figure"]
    lines = look_lines(payload["look"], figure) if payload["look"] else []
    if payload["page"]:
        lines.append(page_text(payload["page"]))
    if payload["note"] is not None:
        lines.append(f"note     {figure}: {payload['note']}")
    return "".join(f"{line}\n" for line in lines)


def render_text(payload: FigureLookPayload) -> str:
    """All `figure look` itself prints on stdout; a refused render's line is render's."""
    rendered = f"wrote    {payload['pdf']}\n" if payload["pdf"] else ""
    return rendered + _tail(payload)


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    style = ("figure look: ", "stderr")
    return run_payload(
        "figure look",
        lambda: build_figure_look(args.figure, draft=args.draft, output_dir=args.output_dir),
        _tail,
        as_json=args.json,
        refusals=dict.fromkeys(CATCH, style),
        catch=CATCH,
        progress={
            RENDERING: _rendering,
            RENDER_REFUSED: partial(_render_refused, as_json=args.json),
            RENDERED: partial(_rendered, as_json=args.json),
        },
    )
