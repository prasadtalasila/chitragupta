"""Orchestrates the full enrichment layer:

    Docling -> sentence-transformers/Chroma -> BERTopic -> declared
    keywords -> seed topics

The single entry point, one level deep: the stage modules have no
`__main__` block, so `--stages` is the only way to run them, an invariant
docs/ARCHITECTURE.md states. Each stage probes its own prerequisites and
reports skipped or partial honestly. Every stage writes a **corpus**
artefact, hence the same write lock as sync; per-draft stages (provenance,
render) deliberately don't exist here, need no venv, and shouldn't wait on
a sync. The layer never imports the drafting or review layers.

Usage:
    python -m chitragupta.enrich --target host
    python -m chitragupta.enrich --stages embed,bertopic
    python -m chitragupta.enrich --for-draft content/drafts/chapter.md

The work is `core/corpus/enrich/run.py`'s `build_enrich`; this module
parses, prints its events as they arrive and the summary after it.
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

# The only three refusals `main` prints, all on stdout; anything else stays
# a traceback. A bare line: the loser must not write to the winner's log.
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


# What `--help` prints, deliberately *not* this module's docstring (#152);
# see chitragupta/cli/corpus/__init__.py's DESCRIPTION.
DESCRIPTION = (
    "The enrichment layer: Docling -> embeddings/Chroma -> BERTopic -> "
    "keywords -> seeded topics -> converged topic set -> topic graph. "
    "Each stage probes its own prerequisites and reports honestly."
)


def parse_args() -> argparse.Namespace:
    # prog, or argparse prints an untypable "__main__.py" usage line.
    parser = ClickParser(prog=prog_for("enrich"), description=DESCRIPTION)
    parser.add_argument(
        "--target",
        choices=["host", "docker"],
        default="host",
        help="Informational only -- stages self-probe regardless of this flag.",
    )
    # default=None, so the builder can tell "every stage" from "nothing in
    # particular" (--for-draft narrows the second, is refused against the
    # first); the help text below is the only place both are stated.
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
    return parser.parse_args()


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
    """Enrich's typed events on stdout, flushed, since a non-terminal stdout
    is block-buffered; anything else as any command prints it."""
    text = _line(event)
    if text is None:
        from chitragupta.cli._run import render_event as render_notice

        render_notice(event)
        return
    sys.stdout.write(text)
    sys.stdout.flush()


def render_text(payload: EnrichPayload) -> str:
    """The summary, printed after the work."""
    text = "\n=== Summary ===\n" + "".join(
        f"  {outcome['name']:10s} {outcome['status']}\n" for outcome in payload["stages"]
    )
    errored = payload["errored"]
    if errored:
        text += f"\n{len(errored)} stage(s) errored: {', '.join(errored)}\n"
    return text


def main(configure_logging: bool = False) -> int:
    """Run the selected stages under the pipeline lock.

    `configure_logging` is set only by the chitragupta/enrich.py shim: configure()
    must happen inside the lock, which the builder takes, and tests calling
    main() must not attach handlers or create logs/.
    """
    args = parse_args()
    # Past the parse, so `--help` loads no more than it did.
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
