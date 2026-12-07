"""`python -m chitragupta.draft registry`'s four commands and their argparse tree.

The builders are in `chitragupta/core/draft/registry/_commands.py` and
`_index_command.py`. No `__main__.py`: `python -m chitragupta.draft
registry` is the one front door.
"""

import argparse

from chitragupta.cli.draft import _registry_lines as lines
from chitragupta.cli.draft._book_run import Mode, run
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.registry import RegistryProblems
from chitragupta.core.draft.registry._commands import (
    INDEX_TERMS,
    PAGE,
    WRITTEN,
    build_registry_build,
    build_registry_check,
    build_registry_excerpt,
)
from chitragupta.core.draft.registry._index_command import WARNINGS, build_registry_index
from chitragupta.core.draft.render_output._errors import ConversionError, MissingBinary
from chitragupta.core.draft.spec import SpecError
from chitragupta.core.draft.unit import UnitError
from chitragupta.core.progname import prog_for

_BOOK_HELP = "The book's directory under content/drafts/"
_JSON_HELP = "Machine-readable, for a skill to read"

BUILDS = {  # pylint: disable=invalid-name
    "build": build_registry_build,
    "index": build_registry_index,
    "check": build_registry_check,
    "excerpt": build_registry_excerpt,
}

RENDERS = {  # pylint: disable=invalid-name
    "build": lines.render_build,
    "index": lines.render_index,
    "check": lines.render_check,
    "excerpt": lines.render_excerpt,
}

_OUTLINE = {UnitError: ("[error] ", "stderr"), SpecError: ("[error] ", "stderr")}


def _pandoc(what: str) -> dict:
    return {
        **_OUTLINE,
        RegistryProblems: ("", "stderr"),
        MissingBinary: ("[missing-binary] ", "stderr"),
        ConversionError: (f"[conversion] pandoc could not convert the {what}: ", "stderr"),
    }


MODES = {
    "build": Mode(
        build=lambda a: build_registry_build(
            a.book,
            glossary=a.glossary,
            notation=a.notation,
            index=a.index,
            solutions=a.solutions,
        ),
        lines=lambda _payload: iter(()),
        refusals=_pandoc("glossary"),
        progress={
            WRITTEN: lines.written_lines,
            INDEX_TERMS: lines.index_terms_lines,
            PAGE: lines.page_lines,
        },
    ),
    "index": Mode(
        build=lambda a: build_registry_index(a.book, a.idx),
        lines=lines.summary_lines,
        refusals=_pandoc("index"),
        progress={WARNINGS: lines.warning_lines},
    ),
    "check": Mode(
        build=lambda a: build_registry_check(a.book), lines=lines.check_lines, refusals=_OUTLINE
    ),
    "excerpt": Mode(
        build=lambda a: build_registry_excerpt(a.book, a.unit),
        lines=lines.excerpt_lines,
        refusals=_OUTLINE,
    ),
}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} registry",
        description="Terminology, claims and cross-references over a book's "
        "accepted units. A review aid: `check` never blocks; `build --glossary` "
        "refuses to write a page it would have to leave terms out of.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Rebuild the three registries from accepted units")
    p_build.add_argument("book", help=_BOOK_HELP)
    p_build.add_argument(
        "--glossary", metavar="PATH", help="Also write the book's Glossary as LaTeX to PATH"
    )
    p_build.add_argument(
        "--notation", metavar="PATH", help="Also write the book's List of Symbols as LaTeX to PATH"
    )
    p_build.add_argument(
        "--index",
        metavar="PATH",
        help="Also write the index's term table (index-terms.json) to PATH",
    )
    p_build.add_argument(
        "--solutions",
        metavar="PATH",
        help="Also write the book's Solutions page as LaTeX to PATH (back-matter policy)",
    )
    p_build.add_argument("--json", action="store_true", help=_JSON_HELP)

    p_index = sub.add_parser(
        "index", help="Turn a typeset book's .idx into its index, and report on it"
    )
    p_index.add_argument("book", help=_BOOK_HELP)
    p_index.add_argument(
        "--idx", required=True, metavar="PATH", help="The book's .idx, after its second pass"
    )
    p_index.add_argument("--json", action="store_true", help=_JSON_HELP)

    p_check = sub.add_parser("check", help="What the registries disagree on (always exits 0)")
    p_check.add_argument("book", help=_BOOK_HELP)
    p_check.add_argument("--json", action="store_true", help=_JSON_HELP)

    p_excerpt = sub.add_parser(
        "excerpt", help="What one unit's generation should be told about the rest"
    )
    p_excerpt.add_argument("book", help=_BOOK_HELP)
    p_excerpt.add_argument("unit", help="The section's `{#id}` from the outline")
    p_excerpt.add_argument("--json", action="store_true", help=_JSON_HELP)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return run(f"draft registry {args.command}", MODES[args.command], args)
