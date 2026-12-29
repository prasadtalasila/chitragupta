"""`profile card`: the author's reader cards and the shipped samples."""

import argparse
from functools import partial

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.profile.cards import (
    CardCheckPayload,
    CardListPayload,
    CardShowPayload,
    CardWritten,
    build_card_check,
    build_card_copy,
    build_card_delete,
    build_card_knows,
    build_card_list,
    build_card_show,
)
from chitragupta.core.progname import prog_for

HELP = {
    "list": "The cards, the samples and yours, with their problems",
    "show": "One card's text",
    "check": "Report each problem in one card, with its line; exits 1 when there is one",
    "copy": "Copy a card under a new name, so it can be edited",
    "knows": "Move terms to Use freely on one of your cards, or add them there",
    "delete": "Delete one of your cards",
}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('profile')} card",
        description="Reader cards: who a draft is written for, and what that reader knows. "
        "The samples are read-only; copy one to make it yours.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for command, text in HELP.items():
        each = sub.add_parser(command, help=text)
        if command != "list":
            each.add_argument("name", help="A card, as `list` prints it")
        if command == "copy":
            each.add_argument("new_name", help="Lower-case letters, digits and hyphens")
        if command == "knows":
            each.add_argument("terms", nargs="+", help="Each term, quoted when it has spaces")
        each.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def _build(args: argparse.Namespace) -> dict:
    if args.command == "list":
        return build_card_list()
    if args.command == "show":
        return build_card_show(args.name)
    if args.command == "check":
        return build_card_check(args.name)
    if args.command == "copy":
        return build_card_copy(args.name, args.new_name)
    if args.command == "knows":
        return build_card_knows(args.name, args.terms)
    return build_card_delete(args.name)


def _list(payload: CardListPayload) -> str:
    lines = []
    for row in payload["cards"]:
        kind = "sample" if row["sample"] else "yours"
        extra = f"  ({row['problems']} problem(s))" if row["problems"] else ""
        hides = "  (hides a sample)" if row["hides_sample"] else ""
        lines.append(f"{row['name']}  {kind}  {row['title']}{extra}{hides}\n")
    return "".join(lines)


def _show(payload: CardShowPayload) -> str:
    return payload["text"] if payload["text"].endswith("\n") else payload["text"] + "\n"


def _check(payload: CardCheckPayload) -> str:
    if not payload["problems"]:
        return f"The card {payload['name']} has no problems.\n"
    lines = [f"line {each['line']}: {each['text']}\n" for each in payload["problems"]]
    return "".join(lines)


def _copied(payload: CardWritten) -> str:
    return f"Copied to {payload['name']}: {payload['path']}\n"


def _updated(payload: CardWritten) -> str:
    return f"Updated {payload['name']}: {payload['path']}\n"


def _deleted(payload: CardWritten) -> str:
    return f"Deleted {payload['name']}: {payload['path']}\n"


BUILDS = {  # pylint: disable=invalid-name
    "list": build_card_list,
    "show": build_card_show,
    "check": build_card_check,
    "copy": build_card_copy,
    "knows": build_card_knows,
    "delete": build_card_delete,
}
RENDERS = {  # pylint: disable=invalid-name
    "list": _list,
    "show": _show,
    "check": _check,
    "copy": _copied,
    "knows": _updated,
    "delete": _deleted,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        f"profile card {args.command}",
        partial(_build, args),
        RENDERS[args.command],
        as_json=args.json,
    )
