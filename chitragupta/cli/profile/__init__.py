"""The profile layer's entry point, `python -m chitragupta.profile <verb>`, one level deep."""

import argparse
import sys

from chitragupta.cli.command_help import verbs
from chitragupta.cli.help_format import dispatcher_parser
from chitragupta.cli.profile import card
from chitragupta.core.progname import prog_for

VERBS = {verb: (module, verbs("profile")[verb]) for verb, module in {"card": card}.items()}

DESCRIPTION = "The profile layer: the cards that say who a draft is written for."


def build_parser() -> argparse.ArgumentParser:
    rows = [(verb, text) for verb, (_, text) in VERBS.items()]
    return dispatcher_parser(prog_for("profile"), DESCRIPTION, rows, "verb")


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.verb is None:
        parser.print_help()
        return 0
    from chitragupta.cli._run import notices

    with notices():
        return VERBS[args.verb][0].main(args.rest)
