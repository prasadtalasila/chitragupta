"""`review sources`: every citation's Source card, from the filed reports."""

import argparse
from pathlib import Path

from chitragupta.cli import _run
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.review import _sources_render
from chitragupta.core.review.sources import SourcesPayload, build_sources

BUILD = build_sources  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(description="Every citation's Source card, from the filed reports.")
    parser.epilog = (
        "Examples:\n"
        "$ python -m chitragupta.review sources content/drafts/<topic>/<stem>.md\n"
        "$ python -m chitragupta.review sources content/drafts/<topic>/<stem>.md --json"
    )
    parser.add_argument("draft", help="Path to the draft")
    parser.add_argument(
        "--json", action="store_true", help="Print the cards as JSON instead of as text"
    )
    return parser


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _run.run(
        "review sources", lambda: build_sources(Path(args.draft)), render_text, as_json=args.json
    )


def _support(payload: SourcesPayload) -> str:
    if payload["support_report"] == "missing":
        return "support report: none filed"
    changed = payload["changed_since_support"]
    return f"support report: {payload['support_report']}, {changed} sentences changed since"


def render_text(payload: SourcesPayload) -> str:
    head = [
        f"Sources for {payload['draft']}: {payload['citations']} citations",
        f"provenance report: {payload['provenance_report']}",
        _support(payload),
    ]
    cards = ["\n".join(_sources_render.card_lines(card)) for card in payload["cards"]]
    return "\n\n".join(["\n".join(head), *cards]) + "\n"
