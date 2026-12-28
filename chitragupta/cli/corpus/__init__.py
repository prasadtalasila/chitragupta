"""The corpus layer's single entry point, `python -m chitragupta.corpus <verb>`, one level deep
(docs/ARCHITECTURE.md states the invariant).

Verbs are imported lazily: `sync` needs bibtexparser, while `ledger` must stay on the bare-`python`
rung (docs/LADDERS.md). This file takes no write lock: `sync` holds it, and `ledger` must work
during a sync.
"""

import argparse
import importlib
import sys

from chitragupta.cli.command_help import verbs
from chitragupta.cli.help_format import dispatcher_parser
from chitragupta.core.progname import prog_for

VERBS = {
    verb: (module, verbs("corpus")[verb])
    for verb, module in {
        "sync": "chitragupta.cli.corpus.sync",
        "ledger": "chitragupta.cli.corpus.ledger",
        "topics": "chitragupta.cli.corpus.topics",
        "discover": "chitragupta.cli.corpus.discover",
        "citations": "chitragupta.cli.corpus.citations",
        "pdf": "chitragupta.cli.corpus.pdf",
    }.items()
}

# Deliberately not the module docstring, which is design commentary (#152).
DESCRIPTION = "The corpus layer: bring the ledger up to date, or read what it recorded."


def build_parser() -> argparse.ArgumentParser:
    rows = [(verb, text) for verb, (_, text) in VERBS.items()]
    return dispatcher_parser(prog_for("corpus"), DESCRIPTION, rows, "verb")


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.verb is None:
        parser.print_help()
        return 0
    from chitragupta.cli._run import notices

    with notices():
        return importlib.import_module(VERBS[args.verb][0]).main(args.rest)
