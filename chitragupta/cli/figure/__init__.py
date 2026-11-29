"""`python -m chitragupta figure sync [PATH ...] [--check]` (#1013),
`python -m chitragupta figure check <figure.tex> [--page article|book]
[--width PT] [--layout NAME] [--json]` (#1053, #1057, #1140) and `python -m chitragupta figure new
<figures-dir> <name> --layout ID` and `python -m chitragupta figure look
<figure.tex> [--draft DRAFT] [--output-dir DIR]` (#1052, #1123).

Exit codes: 2 always means nothing useful was done (usage error, missing
tool, broken install, or for `look` a figure outside `content/drafts/` with
no `--output-dir`, which could overwrite a same-named look, #1123).
`new` never writes half. `look` exits 0 even on a failed compile or draft
render. `check` exits 0 whatever it finds: findings are the skill's to
resolve, never an exit code's. `sync` exits 0 (an aid reports) except
`--check`, which exits 1 if any file is not current, for `git-hooks/pre-commit`.

For a modified region, see docs/TIKZ-STYLE.md, "The house figure style".
"""

import sys

from chitragupta.core.figure._block import load_house
from chitragupta.core.figure._sync import run
from chitragupta.core.progname import prog_for
from chitragupta.cli.figure import check, look, new, sync
from chitragupta.cli.figure.check import _check
from chitragupta.cli.figure.look import _look
from chitragupta.cli.figure.new import _new
from chitragupta.cli.figure.sync import _print
from chitragupta.cli.help_format import ClickParser


def build_parser() -> ClickParser:
    parser = ClickParser(
        prog=prog_for("figure"),
        description="Start, check and look at one figure, and keep the house block current.",
    )
    verbs = parser.add_subparsers(dest="verb", required=True)
    sync.add_parser(verbs)
    new.add_parser(verbs)
    look.add_parser(verbs)
    check.add_parser(verbs)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import notices

    with notices():
        if args.verb == "check":
            return _check(args)
        if args.verb == "look":
            return _look(args)
        try:
            house = load_house()
        except (OSError, ValueError) as exc:
            print(
                f"figure {args.verb}: cannot read the house block: {exc}. "
                "`chitragupta doctor` checks the install.",
                file=sys.stderr,
            )
            return 2
        if args.verb == "new":
            return _new(args, house)
        outcomes = run(args.paths, house, check=args.check)
        if not outcomes:
            print("figure sync: no figure files found")
            return 0
        _print(outcomes)
        return 1 if args.check and any(o.action != "current" for o in outcomes) else 0
