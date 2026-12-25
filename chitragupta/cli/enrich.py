"""The enrichment layer's single entry point: stage modules have no `__main__` block, so `--stages`
is the only way to run them (docs/ARCHITECTURE.md states the invariant). Every stage writes a corpus
artefact, hence the same write lock as sync. Never imports the drafting or review layers.
"""

import argparse
import json
import sys
from functools import partial

from chitragupta.cli.help_format import ClickParser
from chitragupta.core import events
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.enrich._scope import SCOPE_REFUSED, ScopeRefused
from chitragupta.core.corpus.enrich.run import STAGE_ORDER, EnrichPayload, build_enrich
from chitragupta.core.progname import prog_for
from chitragupta.core.runlock import AlreadyRunning

BUILD = build_enrich  # pylint: disable=invalid-name

# The only refusals `main` prints; anything else stays a traceback. A bare line: the loser must not
# write to the winner's log.
REFUSALS = {
    AlreadyRunning: ("  ", "stdout"),
    ledger.NoLedger: ("  ", "stdout"),
    ScopeRefused: ("  ", "stdout"),
}

_EMBEDDED = {
    "no_text": " -- no text to embed",
    "unchanged": " -- unchanged, {chunks} chunk(s)",
    "embedded": " -- embedded, {chunks} chunk(s)",
}


# Deliberately not the module docstring (#152).
DESCRIPTION = (
    "The enrichment layer: Docling -> embeddings/Chroma -> BERTopic -> "
    "keywords -> seeded topics -> converged topic set -> topic graph. "
    "Each stage probes its own prerequisites and reports honestly."
)


def parse_args(argv=None) -> argparse.Namespace:
    parser = ClickParser(prog=prog_for("enrich"), description=DESCRIPTION)
    parser.add_argument(
        "--target",
        choices=["host", "docker"],
        default="host",
        help="Informational only -- stages self-probe regardless of this flag.",
    )
    # default=None tells "every stage" from "nothing in particular": --for-draft narrows the second
    # and is refused against the first.
    parser.add_argument(
        "--stages",
        default=None,
        help=f"Comma-separated subset of: {', '.join(STAGE_ORDER)} "
        "(default: all seven, or docling alone with --for-draft)",
    )
    parser.add_argument(
        "--for-draft",
        metavar="PATH",
        help="Scope the docling stage to the papers this draft cites, instead of "
        "the whole corpus. Refused "
        "together with an explicit --stages naming "
        f"{' or '.join(SCOPE_REFUSED)}.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Machine-readable output: JSON Lines, the events and then the result",
    )
    return parser.parse_args(argv)


def _line(event: events.Event) -> str | None:
    kind = event.get("kind")
    if kind == "stage":
        return f"\n=== {event['name']} ===\n"
    if kind == "stage_result":
        detail = event["detail"]
        shown = detail if isinstance(detail, str) else json.dumps(detail, indent=2, default=str)
        return f"[{event['status']}] {shown}\n"
    if kind == "progress":
        return f"  [{event['done']}/{event['total']}] {event['item']}\n"
    if kind == "embed_reached":
        return f"  [{event['position']}/{event['total']}] {event['citekey']}"
    if kind == "embed_done":
        return _EMBEDDED[str(event["outcome"])].format(chunks=event["chunks"]) + "\n"
    return None


def render_event(event: events.Event) -> None:
    """Flushed, since a non-terminal stdout is block-buffered."""
    text = _line(event)
    if text is None:
        from chitragupta.cli._run import render_event as render_notice

        render_notice(event)
        return
    sys.stdout.write(text)
    sys.stdout.flush()


def render_text(payload: EnrichPayload) -> str:
    text = "\n=== Summary ===\n" + "".join(
        f"  {outcome['name']:10s} {outcome['status']}\n" for outcome in payload["stages"]
    )
    errored = payload["errored"]
    if errored:
        text += f"\n{len(errored)} stage(s) errored: {', '.join(errored)}\n"
    return text


def main(argv=None, configure_logging: bool = False) -> int:
    """`configure_logging` is set only by the chitragupta/enrich.py shim. configure() must happen
    inside the lock, which the builder takes.
    """
    args = parse_args(argv)
    # Past the parse, so `--help` loads no more than it needs.
    from chitragupta.cli._run import run, run_lines

    options = {
        "stages": args.stages,
        "for_draft": args.for_draft,
        "target": args.target,
        "configure_logging": configure_logging,
    }
    if args.json:
        command = partial(run_lines, build_enrich, options)
    else:
        build = partial(build_enrich, **options, on_event=render_event)
        command = partial(run, "enrich", build, render_text, catch=tuple(REFUSALS))
    return command(refusals=REFUSALS)
