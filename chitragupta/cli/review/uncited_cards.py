"""`review uncited-cards`: every uncited sentence's card, as the webapp gets them."""

import argparse
from pathlib import Path

from chitragupta.cli import _run
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.review import _uncited_render, _units
from chitragupta.core.review.uncited_cards import UncitedCardsPayload, build_uncited_cards

BUILD = build_uncited_cards  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(description="Every uncited sentence's card, from the saved draft.")
    parser.epilog = (
        "Examples:\n"
        "$ python -m chitragupta.review uncited-cards content/drafts/<topic>/<stem>.md\n"
        "$ python -m chitragupta.review uncited-cards content/drafts/<topic>/<stem>.md --json"
    )
    parser.add_argument("draft", help="Path to the draft")
    parser.add_argument(
        "--genre",
        choices=sorted(_units.UNCITED_PROSE),
        help="Read the draft under this genre instead of the one the filed report "
        "was given or its dossier records.",
    )
    parser.add_argument(
        "--json", action="store_true", help="Print the cards as JSON instead of as text"
    )
    return parser


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _run.run(
        "review uncited-cards",
        lambda: build_uncited_cards(Path(args.draft), genre=args.genre),
        render_text,
        as_json=args.json,
    )


def render_text(payload: UncitedCardsPayload) -> str:
    head = [
        f"Uncited cards for {payload['draft']}: {len(payload['cards'])} cards",
        f"Genre: {payload['genre'] or 'not recorded'} ({payload['genre_source']}) "
        f"-- uncited prose is {payload['standing']}",
        f"filed report: {payload['report']}",
    ]
    if payload["note"]:
        head.append(payload["note"])
    cards = ["\n".join(_uncited_render.card_lines(card)) for card in payload["cards"]]
    return "\n\n".join(["\n".join(head), *cards]) + "\n"
