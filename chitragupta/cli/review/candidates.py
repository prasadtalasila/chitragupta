"""`review candidates`: each section's uncited candidates, from the filed coverage report."""

import argparse
from pathlib import Path

from chitragupta.cli import _run
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.review.candidates import (
    CoverageCard,
    CoverageCardsPayload,
    build_candidates,
)

BUILD = build_candidates  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(
            description="Each section's uncited candidates, from the filed coverage report."
        )
    parser.epilog = (
        "Examples:\n"
        "$ python -m chitragupta.review candidates content/drafts/<topic>/<stem>.md\n"
        "$ python -m chitragupta.review candidates content/drafts/<topic>/<stem>.md --json"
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
        "review candidates",
        lambda: build_candidates(Path(args.draft)),
        render_text,
        as_json=args.json,
    )


def card_lines(card: CoverageCard) -> list[str]:
    title = card["heading"] or "Whole draft"
    where = f" (line {card['line']})" if card["heading"] else ""
    lines = [f"## {title}{where} · {len(card['to_judge'])} to judge"]
    for row in card["to_judge"]:
        best = min(row["queries"], key=lambda hit: hit["rank"])["query"] if row["queries"] else ""
        lines.append(f"  {row['best_rank']}  {row['citekey']}  {best}")
    lines += [f"  rejected  {row['citekey']}  {row['reason']}" for row in card["rejected"]]
    return lines


def render_text(payload: CoverageCardsPayload) -> str:
    head = [f"Coverage for {payload['draft']}", f"coverage report: {payload['report']}"]
    cards = ["\n".join(card_lines(card)) for card in payload["cards"]]
    return "\n\n".join(["\n".join(head), *cards]) + "\n"
