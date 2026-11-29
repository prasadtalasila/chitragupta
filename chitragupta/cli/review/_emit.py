"""How a split review aid prints: its report when the core shows it, then
the written-files summary, on stderr when stdout is a JSON document."""

import argparse
import json
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from chitragupta.cli._run import print_refusal, render_event
from chitragupta.core import events, review
from chitragupta.core.refusals import Refusal
from chitragupta.core.review._emit import FORMATS_HELP

WRITTEN_ORDER = ("md", "tex", "pdf", "json")


def add_formats(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--formats", default="md,tex,pdf", help=FORMATS_HELP)


def formats(args: argparse.Namespace) -> list[str]:
    """`--formats md,pdf` as `["md", "pdf"]`; `"md, pdf,"` means what its
    author meant."""
    return [fmt.strip() for fmt in args.formats.split(",") if fmt.strip()]


def written_lines(written: Mapping[str, str]) -> str:
    return "".join(f"  {fmt:4s} {written[fmt]}\n" for fmt in WRITTEN_ORDER if fmt in written)


def run(
    draft: str,
    build: Callable[[Path], Mapping[str, Any]],
    render_report: Callable[[Any], str],
    *,
    as_json: bool,
) -> int:
    """Exits 0 whatever the aid found: a review aid is advisory."""
    # Only the draft check is a refusal here: any other raise leaves as it
    # did before the split (the dispatcher catches `NoLedger`).
    try:
        path = review.reviewable(Path(draft))
    except Refusal as exc:
        return print_refusal(exc, {})

    def show(event: events.Event) -> None:
        if event.get("kind") != review.REPORT_READY:
            render_event(event, as_json=as_json)
            return
        report = event["report"]
        sys.stdout.write(json.dumps(report, indent=2) + "\n" if as_json else render_report(report))

    with events.sink(show):
        payload = build(path)
    (sys.stderr if as_json else sys.stdout).write(written_lines(payload["written"]))
    return 0
