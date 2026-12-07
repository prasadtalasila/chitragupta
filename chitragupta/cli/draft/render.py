"""The `python -m chitragupta.draft render` entry point."""

import argparse
from typing import Any

from chitragupta.core import config
from chitragupta.core.page import ARTICLE
from chitragupta.core.draft.render import REFUSED, RenderPayload, build_render
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, Refusal, ToolMissing

BUILD = build_render  # pylint: disable=invalid-name

# Each printed as the `[error]` or `[missing-binary]` line on stdout a skill
# reacts to: skills warn and carry on, as the draft is fine. A draft path
# that names no file is bad usage instead: stderr, exit 2 (`_run.py`).
CATCH = (*REFUSED, NotFound)
REFUSALS = {ToolMissing: ("[missing-binary] ", "stdout"), Refusal: ("[error] ", "stdout")}


def _format_arg(value: str) -> str:
    """argparse `type=` for `--format`: one format, not a list.

    A comma list once wrote `<stem>.md,tex,pdf` and exited 0 (#389). Not an
    allowlist: pandoc's `-o` infers many writers from the extension, and a
    comma is never part of one.
    """
    if "," in value:
        raise argparse.ArgumentTypeError(
            f"{value!r} looks like a list, not one format. --format takes exactly "
            "one (e.g. --format pdf, --format tex, --format docx) -- render each "
            "needed format with its own --format. A review aid's plural --formats "
            "is the one that takes a comma-separated list."
        )
    return value


def _build_parser() -> argparse.ArgumentParser:
    """This command's flags, and nothing else."""

    parser = ClickParser(
        prog=f"{prog_for('draft')} render",
        description="Render a Pandoc-markdown or LaTeX draft to tex/pdf/docx.",
    )
    parser.add_argument("input", help="Path to the draft file (Markdown or LaTeX)")
    parser.add_argument(
        "--format",
        dest="output_format",
        default="pdf",
        type=_format_arg,
        help="Output format (default: pdf)",
    )
    parser.add_argument(
        "--documentclass",
        default=ARTICLE.documentclass,
        help=f"LaTeX documentclass (default: {ARTICLE.documentclass})",
    )
    parser.add_argument(
        "--fontsize",
        default=ARTICLE.fontsize,
        help=f"LaTeX font size (default: {ARTICLE.fontsize})",
    )
    parser.add_argument(
        "--papersize",
        default=ARTICLE.papersize,
        help='LaTeX paper size, without the "paper" suffix pandoc appends itself '
        f"(default: {ARTICLE.papersize})",
    )
    parser.add_argument(
        "--margin",
        default=ARTICLE.margin,
        help=f"Page margin, passed to the geometry package (default: {ARTICLE.margin})",
    )
    parser.add_argument(
        "--csl",
        default=None,
        help=f"CSL style for citations and the bibliography (default: {config.CSL_STYLE_PATH})",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Write the output here instead of content/rendered/<mirrored path>, "
        "a pdf's figure looks included. "
        "A book's fragments need no override -- they mirror to the same "
        "directory book.tex is composed into. Confined to content/ like "
        "every other path this writes",
    )
    parser.add_argument(
        "--fragment",
        action="store_true",
        help="Emit an \\input-able LaTeX fragment (no preamble) whose top "
        "heading is a chapter, for assembling a book -- see docs/WRITE-A-BOOK.md",
    )
    parser.add_argument(
        "--index-terms",
        default=None,
        metavar="PATH",
        help="With --fragment: place the book index's entries, from the term "
        "table `registry build --index` wrote (docs/book/BOOK-INDEX.md)",
    )
    parser.add_argument(
        "--omit-solutions",
        action="store_true",
        help="With --fragment: leave out a textbook chapter's Solutions and hints, "
        "for a book that prints them in the back matter or not at all "
        "(docs/book/SOLUTIONS.md)",
    )
    parser.add_argument(
        "--no-collapse-citations",
        dest="collapse_citations",
        action="store_false",
        default=None,
        help="Render a consecutive run as [3], [4], [5], [6] instead of [3]-[6] "
        "-- i.e. leave the CSL style exactly as it is on disk",
    )
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def _options(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "documentclass": args.documentclass,
        "fontsize": args.fontsize,
        "papersize": args.papersize,
        "margin": args.margin,
        "csl": args.csl,
        "collapse_citations": args.collapse_citations,
        "output_dir": args.output_dir,
        "fragment": args.fragment,
        "index_terms": args.index_terms,
        "omit_solutions": args.omit_solutions,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entry point -- deliberately independent of chitragupta/cli/enrich.py.

    That one drags in the multi-GB `.venv-full`; this must run under bare `python`.
    """
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.index_terms and not args.fragment:
        parser.error("--index-terms needs --fragment: only a book's chapters carry index entries")
    if args.omit_solutions and not (args.fragment and args.output_format == "tex"):
        parser.error(
            "--omit-solutions needs --fragment --format tex: only a book's chapters "
            "move or hide their solutions"
        )
    from chitragupta.cli._run import run

    return run(
        "draft render",
        lambda: build_render(args.input, args.output_format, **_options(args)),
        render_text,
        as_json=args.json,
        refusals=REFUSALS,
        catch=CATCH,
    )


def render_text(payload: RenderPayload) -> str:
    return f"{payload['output']}\n"
