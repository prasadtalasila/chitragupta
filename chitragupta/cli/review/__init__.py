"""The review layer's single entry point: `python -m chitragupta.review <aid>`. Read-only aids over
a finished draft: none is a gate, takes the write lock, or blocks a draft. Subcommands are the keys
of `review.AIDS`, which are also the report suffixes. No aid module has a `__main__`
(docs/ARCHITECTURE.md states the invariant).
"""

import argparse
import sys

from chitragupta.core.corpus import ledger
from chitragupta.core.progname import prog_for
from chitragupta.cli.review._registry import AIDS, VERBS
from chitragupta.cli.help_format import ClickParser


# Deliberately not the module docstring (#152).
DESCRIPTION = "The review layer: thirteen read-only aids over a finished draft. No gate."


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=prog_for("review"),
        description=DESCRIPTION,
    )
    sub = parser.add_subparsers(dest="verb")
    for name, (module, help_text) in {**AIDS, **VERBS}.items():
        module.build_parser(sub.add_parser(name, help=help_text))
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.verb is None:
        parser.print_help()
        return 0
    # Aids read the ledger read-only (#843); none, or one needing a sync, stops here with a
    # refusal.
    from chitragupta.cli._run import notices

    with notices():
        try:
            return {**AIDS, **VERBS}[args.verb][0].run(args)
        except ledger.NoLedger as exc:
            print(f"[error] {exc}", file=sys.stderr)
            return 1
