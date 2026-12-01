"""Deterministic pipeline entrypoint: bib file -> ledger -> parsed text.

Safe to run unattended / on a schedule (idempotent, incremental):
    python -m chitragupta.corpus sync

A citekey that drops out of the bib file is only *reported* unless
--remove-stale is passed. No generation and no LLM calls: the bib file is
the source of truth for citekeys. Needs `bibtexparser` (.venv-full).

The work is `core/corpus/sync.py`'s `build_sync`; this module parses,
prints its events as they arrive and the payload's tail after it.
"""

import sys
from functools import partial

from chitragupta.cli._run import run as run_command
from chitragupta.cli._run import run_lines
from chitragupta.cli._run import render_event as render_notice
from chitragupta.cli.help_format import ClickParser
from chitragupta.core import events
from chitragupta.core.corpus import bib_reader, ledger, sync_report
from chitragupta.core.corpus.sync import SyncPayload, build_sync
from chitragupta.core.progname import prog_for
from chitragupta.core.runlock import AlreadyRunning
from chitragupta.core.verdicts import exit_code

BUILD = build_sync  # pylint: disable=invalid-name

# `EX_USAGE` from sysexits, chosen because it is none of the codes
# docs/CLI.md publishes. See refuse_direct_invocation.
EXIT_COMMAND_REMOVED = 64

# The only two refusals `main` prints; anything else stays a traceback. A
# bare line: the loser must not write to the winner's log file.
REFUSALS = {AlreadyRunning: ("  ", "stderr"), ledger.PruneRefused: ("  ", "stderr")}

# Timed-out citekeys named before "(+N more)": enough to name a handful of
# long documents in full, few enough that a wholesale timeout stays one line.
_MAX_NAMED_TIMEOUTS = 10

_LINES = {
    "bib_reading": "Reading bibliography from {path} ...",
    "bib_found": "  found {count} bibliographic item(s)",
    "parsing": "  parsing {count} document(s) with {workers} workers",
    "parsed": "  parsed  {citekey}",
    "no_pdf": "  no-pdf  {citekey}: {detail}",
    "stale": "  stale   {citekey} {detail}",
    "pruned": "  pruned  {citekey} {detail}",
}


# Text mode prints no line for it: the `[k/N]` log record on stderr is that line.
SILENT = frozenset({"progress"})


def render_event(event: events.Event) -> None:
    """Sync's typed events on stdout, flushed; anything else as any command
    prints it."""
    if event.get("kind") in SILENT:
        return
    template = _LINES.get(str(event.get("kind")))
    if template is None:
        render_notice(event)
        return
    sys.stdout.write(template.format_map(event) + "\n")
    sys.stdout.flush()


def render_text(payload: SyncPayload) -> str:
    """Everything printed after the work: summary, warnings, hint, paths."""
    text = sync_report.summary_line(payload) + "\n" + _parse_warnings(payload)
    stale_count = payload["stale_count"]
    if stale_count and not payload["remove_stale"] and not payload["suspicious"]:
        text += (
            f"Review the {stale_count} stale item(s) above, then re-run with "
            "--remove-stale to delete them from the ledger.\n"
        )
    return text + f"Ledger:      {payload['ledger']}\nParsed text: {payload['parsed_dir']}/\n"


def _parse_warnings(payload: SyncPayload) -> str:
    """The per-cause WARNING lines that follow the summary."""
    text = ""
    timed_out = payload["timed_out"]
    if timed_out:
        # Its own line because the fix is a config value, not the PDF.
        # Named, since a few citekeys point at those documents while most of
        # the corpus points at the limit; capped at _MAX_NAMED_TIMEOUTS
        # because past that the count is the diagnosis.
        named = ", ".join(timed_out[:_MAX_NAMED_TIMEOUTS])
        if len(timed_out) > _MAX_NAMED_TIMEOUTS:
            named += f", (+{len(timed_out) - _MAX_NAMED_TIMEOUTS} more)"
        text += (
            f"  WARNING: {len(timed_out)} document(s) hit the "
            f"{payload['document_timeout']}s [parser].document_timeout and were "
            f"not parsed: {named}. Raise that setting (or switch it "
            "off) and re-run with --reparse -- a timeout is recorded as a "
            "deterministic failure, so it is not retried on its own.\n"
        )
    low_quality = payload["low_quality"]
    if low_quality:
        # Named in full: a few citekeys point at those documents, most of
        # the corpus at the backend.
        text += (
            f"  WARNING: {len(low_quality)} document(s) look like the parser lost "
            f"word boundaries: {', '.join(low_quality)}. See config.toml's "
            f"[parser] quality-guard settings and docs/PDF-PARSER.md.\n"
        )
    return text + _no_pdf_breakdown(payload["no_pdf_reasons"])


def _no_pdf_breakdown(reasons: dict[str, int]) -> str:
    # The aggregate "without a PDF attachment" wording above is pinned by
    # callers and tests; this tells "never had a PDF" from a path gone
    # missing or an HTML-only snapshot, both worth fixing.
    if not reasons:
        return ""
    breakdown = ", ".join(
        f"{reasons[reason]} {label}"
        for reason, label in bib_reader.PDF_RESOLUTION_LABELS.items()
        if reasons.get(reason)
    )
    return f"  no-PDF breakdown: {breakdown}\n"


def _print(payload: SyncPayload) -> int:
    sys.stdout.write(render_text(payload))
    return exit_code("corpus sync", payload)


def run(remove_stale: bool = False, reparse: bool = False) -> int:
    """A sync in this process, printed as the command prints it, with no
    log file configured; its refusals raise."""
    return _print(build_sync(remove_stale=remove_stale, reparse=reparse, on_event=render_event))


def main(argv: "list[str] | None" = None) -> int:
    """`python -m chitragupta.corpus sync`, reached through chitragupta/cli/corpus/__init__.py."""
    parser = ClickParser(
        prog=f"{prog_for('corpus')} sync",
        description="Sync content/ledger.sqlite from the bib file "
        "(the corpus layer -- deterministic).",
    )
    parser.add_argument(
        "--reparse",
        action="store_true",
        help="Re-extract every PDF, ignoring the ledger's record of what is already parsed "
        "(use when output is recorded as fine but you have reason to doubt it)",
    )
    parser.add_argument(
        "--remove-stale",
        action="store_true",
        help="Delete ledger rows for citekeys no longer in the bib file "
        "(default: report only, don't delete)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Machine-readable output: JSON Lines, the events and then the result",
    )
    args = parser.parse_args(argv)
    options = {
        "remove_stale": args.remove_stale,
        "reparse": args.reparse,
        "configure_logging": True,
    }
    if args.json:
        run = partial(run_lines, build_sync, options)
    else:
        build = partial(build_sync, **options, on_event=render_event)
        run = partial(run_command, "corpus sync", build, render_text, catch=tuple(REFUSALS))
    return run(refusals=REFUSALS)


def refuse_direct_invocation() -> int:
    """`python -m chitragupta.sync` is not a command any more -- say so.

    Removed in 5.2.0, after which it silently exited 0. That mattered here
    alone, since sync runs from crontabs where the exit code is all anyone
    reads (#151: two bench harnesses timed a sync that never ran). Parses
    nothing, takes no lock, syncs nothing.

    **Exit 64, not 2.** docs/CLI.md publishes `2` as "another run holds
    the lock", which a scheduler treats as harmless. stderr, so the
    documented stdout stays empty.
    """
    print(
        "python -m chitragupta.sync was removed in 5.2.0 and does nothing. "
        "Use: chitragupta corpus sync",
        file=sys.stderr,
    )
    return EXIT_COMMAND_REMOVED
