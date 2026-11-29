"""How a split review aid prints: its report when the core shows it, then
the written-files summary, on stderr when stdout is a JSON document."""

import argparse
import json
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from chitragupta.cli._run import Style, print_refusal, render_event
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
    what: str = "draft",
    refusals: Mapping[type, Style] | None = None,
    not_yet_printed: tuple[str, ...] = (),
) -> int:
    """Exits 0 whatever the aid found: a review aid is advisory."""
    # Only the draft check, and `refusals` raised before the report shows,
    # are refusals here: any other raise leaves as it did before the split
    # (the dispatcher catches `NoLedger`).
    try:
        path = review.reviewable(Path(draft), what)
    except Refusal as exc:
        return print_refusal(exc, {})
    shown = []

    def show(event: events.Event) -> None:
        if event.get("kind") != review.REPORT_READY:
            render_event(event, as_json=as_json)
            return
        report = event["report"]
        shown.append(report)
        if as_json:
            printed = {key: value for key, value in report.items() if key not in not_yet_printed}
            sys.stdout.write(json.dumps(printed, indent=2) + "\n")
        else:
            sys.stdout.write(render_report(report))

    table = refusals or {}
    with events.sink(show):
        try:
            payload = build(path)
        except tuple(table) as exc:
            if shown:
                raise
            return print_refusal(exc, table)
    (sys.stderr if as_json else sys.stdout).write(written_lines(payload["written"]))
    return 0
