"""How a split review aid prints: its report when the core shows it, then the written-files summary,
on stderr when stdout is a JSON document. The document carries `written`, so it prints once the
filing is done.
"""

import argparse
import json
import sys
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Any

from chitragupta.cli._run import Style, print_refusal, render_event, with_dispatched
from chitragupta.cli.help_format import ClickParser
from chitragupta.core import events, install, results, review
from chitragupta.core.refusals import Refusal

WRITTEN_ORDER = ("md", "tex", "pdf", "json")

# Every aid's --formats help, written once so it cannot drift. Matches docs/CLI.md.
FORMATS_HELP = (
    "Additional formats to render beside the Markdown report (default: "
    "md,tex,pdf). The .md is always written -- it is the report; tex and "
    "pdf are renders of it: tex needs pandoc, and pdf needs pandoc and "
    f"LuaLaTeX with the fonts {install.remedy('os-deps')} installs."
)


def add_formats(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--formats", default="md,tex,pdf", help=FORMATS_HELP)


def report_parser(
    parser: argparse.ArgumentParser | None, description: str, *, draft: str, printed: str
) -> argparse.ArgumentParser:
    """For an aid with no option of its own; `printed` is what `--json` prints. The description
    goes only to a parser made here, as the dispatcher's subparser has none.
    """
    if parser is None:
        parser = ClickParser(description=description)
    parser.add_argument("draft", help=draft)
    parser.add_argument(
        "--json",
        action="store_true",
        help=f"Print the {printed} as JSON instead of as text. "
        "--write files it beside the report either way.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Also write the report to content/review/, mirroring the "
        "draft's path. Off by default: printing is the usual use.",
    )
    add_formats(parser)
    return parser


def formats(args: argparse.Namespace) -> list[str]:
    return [fmt.strip() for fmt in args.formats.split(",") if fmt.strip()]


def written_lines(written: Mapping[str, str]) -> str:
    return "".join(f"  {fmt:4s} {written[fmt]}\n" for fmt in WRITTEN_ORDER if fmt in written)


def run(
    draft: str,
    build: "partial[Mapping[str, Any]]",
    render_report: Callable[[Any], str],
    *,
    as_json: bool,
    what: str = "draft",
    refusals: Mapping[type, Style] | None = None,
    not_yet_printed: tuple[str, ...] = (),
    renderers: Mapping[str, Callable[[events.Event], None]] | None = None,
) -> int:
    """Exits 0 whatever the aid found: a review aid is advisory. `build` is given all but the draft,
    so a draft refused before it runs still takes its envelope.
    """
    # Only the draft check, and `refusals` raised before the report shows, are refusals here: any
    # other raise propagates (the dispatcher catches `NoLedger`; under `--json` this prints it).
    try:
        path = review.reviewable(Path(draft), what)
    except Refusal as exc:
        if as_json:
            results.refused(exc, build.func, *build.args, Path(draft), **build.keywords)
        return print_refusal(exc, {}, as_json=as_json)
    shown = []
    typed = renderers or {}

    def show(event: events.Event) -> None:
        if event.get("kind") in typed:
            typed[event["kind"]](event)
            return
        if event.get("kind") != review.REPORT_READY:
            render_event(event, as_json=as_json)
            return
        report = event["report"]
        shown.append(report)
        if not as_json:
            sys.stdout.write(render_report(report))

    def print_json(document: Mapping[str, Any]) -> None:
        printed = {key: value for key, value in document.items() if key not in not_yet_printed}
        sys.stdout.write(json.dumps(printed, indent=2) + "\n")

    table = with_dispatched(refusals or {}, as_json)
    with events.sink(show):
        try:
            payload = build(path)
        except BaseException as exc:
            if isinstance(exc, tuple(table)) and not shown:
                return print_refusal(exc, table, as_json=as_json)
            # A failed filing still leaves the document on stdout.
            if as_json and shown:
                print_json(shown[0])
            raise
    if as_json:
        print_json(payload)
    (sys.stderr if as_json else sys.stdout).write(written_lines(payload["written"]))
    return 0
