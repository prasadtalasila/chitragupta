"""`python -m chitragupta.draft spec`'s seven commands and their argparse tree.

The builders are in `chitragupta/core/draft/spec/`. No `__main__.py`:
`python -m chitragupta.draft spec` is this layer's one front door
(docs/ARCHITECTURE.md's one-entry-point-per-layer invariant).
"""

import argparse
import sys

from chitragupta.cli.draft import _spec_lines as lines
from chitragupta.cli.draft._book_run import Mode, run
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.spec import SpecError
from chitragupta.core.draft.spec._edit import build_spec_write
from chitragupta.core.draft.spec._align import build_spec_align
from chitragupta.core.draft.spec._commands import (
    SIGNED,
    WRITTEN,
    build_spec_init,
    build_spec_show,
    build_spec_sign,
    build_spec_status,
)
from chitragupta.core.draft.spec._read import SpecProblems
from chitragupta.core.draft.spec._seed import build_spec_seed
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

_BOOK_HELP = "The book's directory under content/drafts/ (it need not exist yet)"
_JSON_HELP = "Machine-readable, for a skill to read"

BUILDS = {  # pylint: disable=invalid-name
    "init": build_spec_init,
    "show": build_spec_show,
    "sign": build_spec_sign,
    "status": build_spec_status,
    "align": build_spec_align,
    "seed": build_spec_seed,
    "write": build_spec_write,
}

RENDERS = {  # pylint: disable=invalid-name
    "init": lines.render_init,
    "show": lines.render_show,
    "sign": lines.render_sign,
    "status": lines.render_status_view,
    "align": lines.render_align,
    "seed": lines.render_seed,
    "write": lines.render_write,
}

# Parse problems print bare: each line of the message carries its `[spec]`.
_ERROR = ("[error] ", "stderr")
_PROBLEMS = {SpecError: _ERROR, SpecProblems: ("", "stderr")}

MODES = {
    "init": Mode(
        build=lambda a: build_spec_init(a.book, title=a.title, author=a.author),
        lines=lines.scaffolded_lines,
        refusals={SpecError: _ERROR, Conflict: _ERROR},
        progress={WRITTEN: lines.wrote_spec},
    ),
    "show": Mode(
        build=lambda a: build_spec_show(a.book, unit=a.unit, text=a.text),
        lines=lines.show_lines,
        refusals={**_PROBLEMS, NotFound: _ERROR, UsageRefused: _ERROR},
    ),
    "sign": Mode(
        build=lambda a: build_spec_sign(a.book, by=a.by),
        lines=lines.stamped_lines,
        refusals=_PROBLEMS,
        progress={SIGNED: lines.signed_lines},
    ),
    "status": Mode(
        build=lambda a: build_spec_status(a.book, pipeline=a.pipeline, all_books=a.all),
        lines=lines.status_view_lines,
        refusals={**_PROBLEMS, UsageRefused: _ERROR},
    ),
    "align": Mode(
        build=lambda a: build_spec_align(a.book),
        lines=lines.align_lines,
        refusals=_PROBLEMS,
        sort_keys=True,
    ),
    "seed": Mode(
        build=lambda a: build_spec_seed(a.book, genre=a.genre, dry_run=a.dry_run),
        lines=lines.seed_lines,
        refusals={**_PROBLEMS, Conflict: _ERROR},
    ),
    "write": Mode(
        build=lambda a: build_spec_write(a.book, text=sys.stdin.read(), base=a.base),
        lines=lines.written_lines,
        refusals={**_PROBLEMS, Conflict: _ERROR},
    ),
}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} spec",
        description="The outline a book is generated from, and the human "
        "sign-off on it. Stdlib only. Writes under content/specs/, except "
        "`seed`, which hands a chapter's structure to its dossier through "
        "`dossier init` rather than writing there itself.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Write an outline skeleton for a book")
    p_init.add_argument("book", help=_BOOK_HELP)
    p_init.add_argument("--title", help="The book's title (default: the directory's name)")
    p_init.add_argument("--author", help="The name on the title and copyright pages")
    p_init.add_argument("--json", action="store_true", help=_JSON_HELP)

    _add_show_parser(sub)

    p_sign = sub.add_parser("sign", help="Record that a human approved this outline")
    p_sign.add_argument("book", help=_BOOK_HELP)
    p_sign.add_argument("--by", default="", help="Who approved it")
    p_sign.add_argument("--json", action="store_true", help=_JSON_HELP)

    p_status = sub.add_parser("status", help="What the outline holds, and whether it is signed off")
    p_status.add_argument("book", nargs="?", help=_BOOK_HELP)
    p_status.add_argument(
        "--pipeline",
        action="store_true",
        help="The book's stops: spec, both sign-offs, chapters and assembly, with their state",
    )
    p_status.add_argument("--all", action="store_true", help="Every book a spec describes")
    p_status.add_argument("--json", action="store_true", help=_JSON_HELP)

    p_align = sub.add_parser(
        "align", help="Whether each authored chapter still matches the outline"
    )
    p_align.add_argument("book", help=_BOOK_HELP)
    p_align.add_argument("--json", action="store_true", help=_JSON_HELP)

    _add_seed_parser(sub)
    _add_write_parser(sub)
    return parser


def _add_show_parser(sub) -> None:
    p_show = sub.add_parser("show", help="The outline as a tree, or one unit's slice")
    p_show.add_argument("book", help=_BOOK_HELP)
    p_show.add_argument("--unit", help="Print this unit's slice instead of the whole tree")
    p_show.add_argument(
        "--text",
        action="store_true",
        help="Add spec.md's text, and what changed since it was signed",
    )
    p_show.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_write_parser(sub) -> None:
    p_write = sub.add_parser(
        "write", help="Replace spec.md with the text on stdin; it never signs the outline"
    )
    p_write.add_argument("book", help=_BOOK_HELP)
    p_write.add_argument(
        "--base", help="Refuse unless spec.md's digest is this one (`spec status` shows it)"
    )
    p_write.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_seed_parser(sub) -> None:
    p_seed = sub.add_parser(
        "seed", help="Write each chapter's declared sections into its dossier outline"
    )
    p_seed.add_argument("book", help=_BOOK_HELP)
    p_seed.add_argument("--genre", required=True, help="The genre for any dossier this creates")
    p_seed.add_argument(
        "--dry-run", action="store_true", help="Say what it would write, and write nothing"
    )
    p_seed.add_argument("--json", action="store_true", help=_JSON_HELP)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return run(f"draft spec {args.command}", MODES[args.command], args)
