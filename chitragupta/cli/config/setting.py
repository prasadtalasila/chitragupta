"""`config set`: its parser, its question and its text."""

import argparse
import sys

from chitragupta.cli.config._text import review_text, saved_text
from chitragupta.core.project_root import discover_project_root
from chitragupta.core.refusals import Refusal
from chitragupta.core.settings import checks
from chitragupta.core.settings.commands import ConfigSavePayload, build_config_set

BUILD = build_config_set  # pylint: disable=invalid-name


def add_parser(verbs) -> None:
    parser = verbs.add_parser("set", help="change settings; all are saved, or none")
    parser.add_argument(
        "pairs", nargs="+", metavar="KEY VALUE", help="table.key and its value, repeated"
    )
    parser.add_argument("--yes", action="store_true", help="save without asking")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")


def confirm(review: checks.Review) -> bool:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise Refusal("there is no terminal to ask at; pass --yes to save")
    print(review_text(review), file=sys.stderr)
    try:
        answer = input("Save? [y/N] ")
    except (EOFError, KeyboardInterrupt):
        return False
    return answer.strip().lower() in ("y", "yes")


def render_text(payload: ConfigSavePayload) -> str:
    return saved_text(payload)


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    if len(args.pairs) % 2:
        print("config set: give each key a value: KEY VALUE [KEY VALUE ...]", file=sys.stderr)
        return 2
    return run_payload(
        "config set",
        lambda: build_config_set(discover_project_root(), args.pairs, args.yes, confirm),
        render_text,
        as_json=args.json,
    )
