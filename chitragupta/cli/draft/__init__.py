"""The drafting layer's single entry point, `python -m chitragupta.draft <verb>`, one level deep
(docs/ARCHITECTURE.md states the invariant). Parses only the verb and forwards the rest verbatim, so
flags cannot drift between two parsers.
"""

import argparse
import sys

from chitragupta.cli.draft import (
    actions,
    book,
    carry,
    diff,
    dossier,
    evidence,
    figures,
    gate,
    paper,
    preferences,
    query,
    references,
    registry,
    render,
    retrieve,
    spec,
    style,
    style_notes,
    tldr,
    tokens,
    unit,
)
from chitragupta.core.corpus import ledger
from chitragupta.cli.command_help import verbs
from chitragupta.cli.help_format import dispatcher_parser
from chitragupta.core.progname import prog_for

VERBS = {
    verb: (module, verbs("draft")[verb])
    for verb, module in {
        "gate": gate,
        "dossier": dossier,
        "retrieve": retrieve,
        "references": references,
        "evidence": evidence,
        "render": render,
        "style": style,
        "spec": spec,
        "unit": unit,
        "registry": registry,
        "book": book,
        "tldr": tldr,
        "style-notes": style_notes,
        "figures": figures,
        "paper": paper,
        "diff": diff,
        "tokens": tokens,
        "carry": carry,
        "query": query,
        "actions": actions,
        "preferences": preferences,
    }.items()
}


# Deliberately not the module docstring (#152).
DESCRIPTION = "The drafting layer: work on one draft -- gate it, cite it, render it."


def build_parser() -> argparse.ArgumentParser:
    rows = [(verb, text) for verb, (_, text) in VERBS.items()]
    return dispatcher_parser(prog_for("draft"), DESCRIPTION, rows, "verb")


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.verb is None:
        parser.print_help()
        return 0
    # The ledger refuses rather than creates (#843): said as an `[error]` line, not a traceback.
    from chitragupta.cli._run import notices

    with notices():
        try:
            return VERBS[args.verb][0].main(args.rest)
        except ledger.NoLedger as exc:
            print(f"[error] {exc}", file=sys.stderr)
            return 1
