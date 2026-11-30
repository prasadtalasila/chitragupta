"""`draft gate`: the hard citation gate every genre skill loops on.

Standard library only, with its builder, so it runs under a bare python3
with no venv (the hooks call it that way).
"""

import sys

from chitragupta.core import events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.citation_gate import CHECKED, GatePayload, build_gate
from chitragupta.core.draft.citation_gate_report import format_file
from chitragupta.core.refusals import NotFound

BUILD = build_gate  # pylint: disable=invalid-name

# stderr only, so nothing on stdout reads as a verdict.
COULD_NOT_READ = (
    "ERROR: the citation gate could not read the ledger, so no citekey was checked.\n"
    f"This is not a verdict on any draft (exit {ledger.EXIT_UNREADABLE}).\n"
)
REFUSALS = {ledger.NoLedger: (COULD_NOT_READ, "stderr"), NotFound: ("", "stderr")}

# Laid out like argparse's --help (#1230), by hand: no non-stdlib imports.
USAGE = """Usage: python -m chitragupta.draft gate [OPTIONS] FILE...

  Fail if a draft cites a citekey the ledger doesn't hold as a parsed
  source: in the .bib, and its PDF parsed. Exit 0 = every citation
  verified, 1 = at least one unresolved citekey, 2 = bad usage,
  3 = the ledger could not be read, so nothing was checked.

  Every argument is a file to check. Reads only content/ledger.sqlite
  via stdlib sqlite3, so it runs under a bare python3 with no venv.

Options:
  -h, --help  Show this message and exit."""


def main(argv: list[str] | None = None) -> int:
    # Not argparse: a stdlib-only gate with no options. -h/--help must
    # still be answered rather than read as a filename.
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 1:
        print(USAGE, file=sys.stderr)
        return 2
    if argv[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    from chitragupta.cli._run import print_refusal, render_event
    from chitragupta.core.verdicts import exit_code

    def show(event: events.Event) -> None:
        if event.get("kind") == CHECKED:
            sys.stdout.write(format_file(event["file"]))
        else:
            render_event(event)

    with events.sink(show):
        try:
            payload = build_gate(argv)
        except (NotFound, ledger.StaleLedger, ledger.UnreadableLedger) as exc:
            return print_refusal(exc, REFUSALS)
    return exit_code("draft gate", payload)


def render_text(payload: GatePayload) -> str:
    return "".join(format_file(checked) for checked in payload["files"])
