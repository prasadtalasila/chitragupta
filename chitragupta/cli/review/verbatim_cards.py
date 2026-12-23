"""`review verbatim-cards`: every flagged passage's card, as the webapp gets them."""

import argparse
from pathlib import Path

from chitragupta.cli import _run
from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review._verbatim_render import card_lines
from chitragupta.core.review.verbatim_cards import VerbatimCardsPayload, build_verbatim_cards
from chitragupta.core.review.verbatim_check._scan_notes import _not_run_lines

BUILD = build_verbatim_cards  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(
            description="Every copied or restated passage's card, from the saved draft."
        )
    parser.epilog = (
        "Examples:\n"
        "$ python -m chitragupta.review verbatim-cards content/drafts/<topic>/<stem>.md\n"
        "$ python -m chitragupta.review verbatim-cards content/drafts/<topic>/<stem>.md --json"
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
        "review verbatim-cards",
        lambda: build_verbatim_cards(Path(args.draft)),
        render_text,
        as_json=args.json,
    )


def render_text(payload: VerbatimCardsPayload) -> str:
    restated = payload["restatements"]
    head = [
        f"Verbatim cards for {payload['draft']}: {len(payload['cards'])} cards",
        *([payload["note"]] if payload["note"] else []),
        *_not_run_lines(restated["not_run"]),
    ]
    if restated["changed"]:
        head.append(f"{restated['changed']} filed restatement(s) no longer match the draft")
    cards = ["\n".join(card_lines(card, payload["draft"])) for card in payload["cards"]]
    return "\n\n".join(["\n".join(head), *cards]) + "\n"
