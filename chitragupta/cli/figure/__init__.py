"""The figure layer's entry point. Exits 0 whatever it finds, except `sync --check`, which
git-hooks/pre-commit relies on to exit 1 when a file is not current. Exit 2 means nothing useful was
done.
"""

from chitragupta.core.progname import prog_for
from chitragupta.cli.figure import check, listing, look, new, sync
from chitragupta.cli.help_format import ClickParser

VERBS = {"list": listing, "sync": sync, "new": new, "look": look, "check": check}


def build_parser() -> ClickParser:
    parser = ClickParser(
        prog=prog_for("figure"),
        description="Start, check and look at one figure, and keep the house block current.",
    )
    verbs = parser.add_subparsers(dest="verb", required=True)
    listing.add_parser(verbs)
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
