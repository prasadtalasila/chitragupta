"""`config`: read and change `config.toml`. Loads no configuration, so it runs when the file is
missing or holds a bad value.
"""

from chitragupta.cli.config import get, listing, setting, wizard
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.progname import prog_for

VERBS = {"list": listing, "get": get, "set": setting, "wizard": wizard}


def build_parser() -> ClickParser:
    parser = ClickParser(
        prog=prog_for("config"),
        description="Read and change config.toml. A change rewrites the file, without your comments.",
    )
    verbs = parser.add_subparsers(dest="verb", required=True)
    for module in VERBS.values():
        module.add_parser(verbs)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import notices

    with notices():
        return VERBS[args.verb].run(args)
