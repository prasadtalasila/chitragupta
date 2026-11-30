"""`figure look`: its parser and text."""

import argparse
from collections.abc import Mapping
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
    FigureLookPayload,
    build_figure_look,
)
from chitragupta.core.figure._look_draft import page_text
from chitragupta.core.refusals import Refusal, ToolMissing
from chitragupta.cli.draft.render import REFUSALS as RENDER_REFUSALS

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


def _render_refused(event: Mapping[str, Any]) -> None:
    from chitragupta.cli._run import stream

    prefix, name = RENDER_REFUSALS[ToolMissing if event["tool_missing"] else Refusal]
    print(f"{prefix}{event['message']}", file=stream(name))


def _rendered(event: Mapping[str, Any]) -> None:
    print(f"wrote    {event['pdf']}")


def _tail(payload: FigureLookPayload) -> str:
    """What prints once the look is built: its files, the page, a note."""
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
        refusals=dict.fromkeys(CATCH, style),
        catch=CATCH,
        progress={RENDER_REFUSED: _render_refused, RENDERED: _rendered},
    )
