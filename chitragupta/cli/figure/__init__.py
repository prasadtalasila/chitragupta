"""`python -m chitragupta figure sync [PATH ...] [--check] [--json]` (#1013),
`python -m chitragupta figure check <figure.tex> [--page article|book]
[--width PT] [--layout NAME] [--json]` (#1053, #1057, #1140) and `python -m chitragupta figure new
<figures-dir> <name> --layout ID` and `python -m chitragupta figure look
<figure.tex> [--draft DRAFT] [--output-dir DIR] [--json]` (#1052, #1123).

Exit codes: 2 always means nothing useful was done (usage error, missing
tool, broken install, or for `look` a figure outside `content/drafts/` with
no `--output-dir`, which could overwrite a same-named look, #1123).
`new` never writes half. `look` exits 0 even on a failed compile or draft
render. `check` exits 0 whatever it finds: findings are the skill's to
resolve, never an exit code's. `sync` exits 0 (an aid reports) except
`--check`, which exits 1 if any file is not current, for `git-hooks/pre-commit`.

For a modified region, see docs/TIKZ-STYLE.md, "The house figure style".
"""

from chitragupta.core.progname import prog_for
from chitragupta.cli.figure import check, look, new, sync
from chitragupta.cli.help_format import ClickParser

VERBS = {"sync": sync, "new": new, "look": look, "check": check}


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
        return VERBS[args.verb].run(args)
