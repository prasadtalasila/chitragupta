"""`draft gate`: the hard citation gate every genre skill loops on. Standard library only, with its
builder: hooks run it under a bare python3 with no venv.
"""

import sys

from chitragupta.core import events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.citation_gate import CHECKED, INVOCATION, GatePayload, build_gate
from chitragupta.core.draft.citation_gate_report import format_file
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, Refusal

BUILD = build_gate  # pylint: disable=invalid-name

# stderr only, so nothing on stdout reads as a verdict.
COULD_NOT_READ = (
    "ERROR: the citation gate could not read the ledger, so no citekey was checked.\n"
    f"This is not a verdict on any draft (exit {ledger.EXIT_UNREADABLE}).\n"
)
REFUSALS = {ledger.NoLedger: (COULD_NOT_READ, "stderr"), NotFound: ("", "stderr")}


# Laid out like argparse's --help (#1230), by hand: no non-stdlib imports.
def usage() -> str:
    return f"""Usage: {prog_for("draft")} gate [OPTIONS] FILE...

  Fail if a draft cites a citekey the ledger doesn't hold as a parsed
  source: in the .bib, and its PDF parsed. Exit 0 = every citation
  verified, 1 = at least one unresolved citekey, 2 = bad usage,
  3 = the ledger could not be read, or a draft or the settings could
  not, so nothing was checked.

  Every argument but --json is a file to check. Reads only
  content/ledger.sqlite via stdlib sqlite3, so it runs under a bare
  python3 with no venv.

Arguments:
  FILE...     {INVOCATION.arguments[0].help}

Options:
  -h, --help  Show this message and exit.
  --json      Machine-readable output"""


def main(argv: list[str] | None = None) -> int:
    # By hand, but -h/--help must still be answered rather than read as a filename.
    argv = sys.argv[1:] if argv is None else argv
    as_json = "--json" in argv
    argv = [arg for arg in argv if arg != "--json"]
    if len(argv) < 1:
        print(usage(), file=sys.stderr)
        return 2
    if argv[0] in ("-h", "--help"):
        print(usage())
        return 0
    from chitragupta.cli import _run
    from chitragupta.core.verdicts import exit_code

    def show(event: events.Event) -> None:
        if event.get("kind") != CHECKED:
            _run.render_event(event, as_json=as_json)
        elif not as_json:
            sys.stdout.write(format_file(event["file"]))

    with events.sink(show):
        try:
            payload = build_gate(argv)
        except (NotFound, ledger.StaleLedger, ledger.UnreadableLedger) as exc:
            return _run.print_refusal(exc, REFUSALS, as_json=as_json)
        except Refusal as exc:
            if not _run.dispatched(exc, as_json, "draft"):
                raise
            return _run.print_dispatched(exc, as_json=as_json)
    if as_json:
        _run.print_document(payload)
    return exit_code("draft gate", payload)


def render_text(payload: GatePayload) -> str:
    return "".join(format_file(checked) for checked in payload["files"])
