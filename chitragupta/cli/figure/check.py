"""`figure check`: its parser and text."""

import argparse
import math
from pathlib import Path

from chitragupta.core.figure._check_report import page_row, report_text
from chitragupta.core.figure._commands import (
    FigureCheckPayload,
    FigureToolMissing,
    FigureUnreadable,
    build_figure_check,
)
from chitragupta.core.figure._layout import layout_names
from chitragupta.core.page import PAGES

BUILD = build_figure_check  # pylint: disable=invalid-name


def add_parser(verbs) -> None:
    figure_check = verbs.add_parser("check", help="report every rule one figure file breaks")
    figure_check.add_argument("figure", type=Path, help="the figure's .tex file")
    figure_check.add_argument(
        "--page",
        choices=list(PAGES),
        help="the page to check against (default: book under a book's drafts, else article)",
    )
    figure_check.add_argument(
        "--width", type=_points, help="target text width in pt (default: the page's)"
    )
    figure_check.add_argument(
        "--layout",
        choices=layout_names(),
        default="",
        help="read the size reports against this layout's reference ranges "
        "(default: the figure's own `%% cg-layout:` line)",
    )
    figure_check.add_argument("--json", action="store_true", help="print the report as JSON")


def _points(text: str) -> float:
    """A width in pt: a positive number, or argparse's usage error."""
    try:
        value = float(text)
    except ValueError:
        value = 0.0
    # `nan` and `inf` parse as floats, and every comparison with `nan` is
    # false, so `--width nan` would switch size-width off without a word.
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError(f"not a positive width in pt: {text!r}")
    return value


def render_text(payload: FigureCheckPayload) -> str:
    path, _, rest = report_text(payload).partition("\n")
    return f"{path}\n{page_row(payload['page'])}\n{rest}\n"


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    return run_payload(
        "figure check",
        lambda: build_figure_check(
            args.figure, page=args.page, width=args.width, layout=args.layout
        ),
        render_text,
        as_json=args.json,
        refusals={
            FigureUnreadable: ("figure check: ", "stderr"),
            FigureToolMissing: ("figure check: ", "stderr"),
        },
        catch=(FigureUnreadable, FigureToolMissing),
    )
