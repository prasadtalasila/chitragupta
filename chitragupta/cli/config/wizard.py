"""`config wizard`: the guided settings, asked in a terminal."""

import argparse
import sys

from chitragupta.cli.config._text import review_text, saved_text
from chitragupta.core.project_root import discover_project_root
from chitragupta.core.refusals import Refusal
from chitragupta.core.settings import Setting, checks
from chitragupta.core.settings.commands import ConfigSavePayload, build_config_wizard

BUILD = build_config_wizard  # pylint: disable=invalid-name


# Not a Refusal: stopping is no failure.
class _Stopped(Exception):
    pass


def add_parser(verbs) -> None:
    wizard = verbs.add_parser("wizard", help="answer the common settings one by one")
    wizard.add_argument("--json", action="store_true", help="print the result as JSON")


def interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


# The conversation is on stderr: stdout holds the result alone, which `--json` needs.
def _say(text: str, end: str = "\n") -> None:
    print(text, end=end, file=sys.stderr, flush=True)


def _input(prompt: str) -> str:
    _say(prompt, end="")
    try:
        return input().strip()
    except (EOFError, KeyboardInterrupt):
        raise _Stopped from None


def ask(setting: Setting, value: str, problem: str) -> str:
    if not interactive():
        raise Refusal("there is no terminal to ask at; use `chitragupta config set`")
    _say(problem or f"\n{setting.name} - {setting.help}")
    if setting.choices and not problem:
        _say(f"  one of: {', '.join(setting.choices)}")
    return _input(f"  {setting.name} [{value or 'unset'}]: ")


def confirm(review: checks.Review) -> bool:
    _say(f"\n{review_text(review)}")
    return _input("Save? [y/N] ").lower() in ("y", "yes")


def render_text(payload: ConfigSavePayload) -> str:
    return saved_text(payload)


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    try:
        return run_payload(
            "config wizard",
            lambda: build_config_wizard(discover_project_root(), ask, confirm),
            render_text,
            as_json=args.json,
        )
    except _Stopped:
        print("\nNothing was written.")
        return 0
