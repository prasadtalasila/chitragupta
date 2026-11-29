"""`figure check`: its parser and handler."""

import argparse
import json
import math
import sys
from pathlib import Path

from chitragupta.core.figure._check import check
from chitragupta.core.figure._check_report import format_text, page_entry, page_row, payload
from chitragupta.core.figure._layout import layout_names
from chitragupta.core.page import PAGES, page_for
from chitragupta.core.draft.render_output._errors import MissingBinary, _require
from chitragupta.core.draft.render_output._figures import _require_tikz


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


def _check(args: argparse.Namespace) -> int:
    try:
        args.figure.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"figure check: {args.figure} is not a readable UTF-8 file: {exc}", file=sys.stderr)
        return 2
    try:
        _require("lualatex")
        _require_tikz()
    except MissingBinary as exc:
        print(
            f"figure check: {exc} Nothing was checked. `chitragupta doctor` checks the install.",
            file=sys.stderr,
        )
        return 2
    on, why = (PAGES[args.page], "--page") if args.page else page_for(args.figure)
    width = on.text_width_pt if args.width is None else args.width
    if args.width is not None:
        why += ", width from --width"
    result = check(args.figure, width, args.layout, on.text_height_pt)
    where = page_entry(on, why)
    if args.json:
        print(json.dumps({**payload(result), "page": where}, indent=2))
    else:
        path, _, rest = format_text(result).partition("\n")
        print(f"{path}\n{page_row(where)}\n{rest}")
    return 0
