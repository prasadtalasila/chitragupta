"""The drafting layer's single entry point: `python -m chitragupta.draft <verb>`.

`gate` is the hard gate every genre skill loops on; the other verbs
(dossier, retrieve, references, evidence, render, style, spec, unit,
registry, tldr, style-notes, figures, paper, diff, tokens, carry) are
listed in `VERBS`, with help text in chitragupta/cli/command_help.py.

One entry point, one level deep, like `corpus` and `review`: no module
under chitragupta/core/draft/ or chitragupta/cli/draft/ has a `__main__` block, so
`python -m chitragupta.core.draft.dossier` runs no command
(docs/ARCHITECTURE.md states the invariant). This parses
only the verb and forwards the rest verbatim to the module's own
`main(argv)`, so flags cannot drift between two parsers. `retrieve`, not
`retrieval`, keeps verbs imperative or noun-like.

Exit codes are each module's own (0 success, 1 refusal, 2 bad usage,
`gate`'s 3 for an unreadable ledger); the one refusal said here is
`ledger.NoLedger`, exit 1.
"""

import argparse
import sys

from chitragupta.cli.draft import (
    book,
    carry,
    diff,
    dossier,
    evidence,
    figures,
    gate,
    paper,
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

# Help strings live in command_help.py, readable without importing a layer.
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
    }.items()
}


# Not the module docstring (#152); see cli/corpus/__init__.py's DESCRIPTION.
DESCRIPTION = "The drafting layer: work on one draft -- gate it, cite it, render it."


def build_parser() -> argparse.ArgumentParser:
    rows = [(verb, text) for verb, (_, text) in VERBS.items()]
    return dispatcher_parser(prog_for("draft"), DESCRIPTION, rows, "verb")


def main(argv=None) -> int:
    """No verb prints the usage and exits 0, as `review` does for a
    missing aid."""
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.verb is None:
        parser.print_help()
        return 0
    # Every verb reads through `ledger.read_connection` (#843), which
    # refuses rather than creates; said as an `[error]` line, not a traceback.
    from chitragupta.cli._run import notices

    with notices():
        try:
            return VERBS[args.verb][0].main(args.rest)
        except ledger.NoLedger as exc:
            print(f"[error] {exc}", file=sys.stderr)
            return 1
