"""`figure look`: its parser and handler."""

import argparse
import sys
from pathlib import Path

from chitragupta.core.figure._look import NoHome, lines, look, require_home
from chitragupta.core.figure._look_draft import look_dir, notes, page_line, refresh
from chitragupta.core.config_path import OutsideContentDir
from chitragupta.cli.draft.render import _build_parser as _render_parser, _rendered
from chitragupta.core.draft.render_output._errors import MissingBinary, _require
from chitragupta.core.draft.render_output._figures import _require_tikz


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


def _look(args: argparse.Namespace) -> int:
    try:
        args.figure.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"figure look: {args.figure} is not a readable UTF-8 file: {exc}", file=sys.stderr)
        return 2
    try:
        require_home(args.figure, args.output_dir)
    except (NoHome, OutsideContentDir) as exc:
        print(f"figure look: {exc} Nothing was written.", file=sys.stderr)
        return 2
    try:
        _require("lualatex")
        _require_tikz()  # pragma: no cover-windows
        _require("pdftoppm")  # pragma: no cover-windows
        if args.draft:  # pragma: no cover-windows
            _require("pandoc")
    except MissingBinary as exc:
        print(
            f"figure look: {exc} Nothing was written. `chitragupta doctor` checks the install.",
            file=sys.stderr,
        )
        return 2
    try:  # pragma: no cover-windows
        if args.draft:
            return _look_in_draft(args.figure, args.draft, args.output_dir)
        print("\n".join(lines(look(args.figure, args.output_dir), args.figure)))
    except (OutsideContentDir, OSError) as exc:  # pragma: no cover-windows
        # Nowhere to write the look is the host's problem, not the figure's.
        print(f"figure look: {exc}", file=sys.stderr)
        return 2
    return 0  # pragma: no cover-windows


def _look_in_draft(figure: Path, draft: Path, output_dir: Path | None) -> int:
    """Render `draft` as `draft render` does, into `output_dir` when given,
    then report `figure`'s look and the page it printed on."""
    elsewhere = [] if output_dir is None else ["--output-dir", str(output_dir)]
    argv = [str(draft), "--format", "pdf", *elsewhere]
    pdf = _rendered(_render_parser().parse_args(argv))
    own = look_dir(draft, figure, output_dir)
    if pdf is None:
        # The render printed why; the figure's own look still stands.
        print("\n".join(lines(look(figure, own), figure)))
        return 0
    refreshed = refresh(draft, pdf, output_dir)
    for line in notes(refreshed):
        print(line, file=sys.stderr)
    print(f"wrote    {pdf}")
    mine = [item for item in refreshed.figures if item.figure.resolve() == figure.resolve()]
    if not mine:
        print("\n".join(lines(look(figure, own), figure)))
        print(f"note     {figure}: no figure marker in {draft} names it, so no page PNG")
        return 0
    item = mine[0]
    if item.look:
        print("\n".join(lines(item.look, figure)))
    if item.page:
        print(page_line(item.page, pdf))
    if item.note or not item.page:
        print(f"note     {figure}: {item.note or refreshed.skipped}")
    return 0
