"""`draft preferences`: the style choices a person keeps making, and the ones they said Yes to."""

import argparse
from functools import partial

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.style.preferences import (
    AGAIN,
    PreferencesPayload,
    build_preferences_accept,
    build_preferences_decline,
    build_preferences_list,
    build_preferences_remove,
)
from chitragupta.core.progname import prog_for

BUILDS = {  # pylint: disable=invalid-name
    "list": build_preferences_list,
    "accept": build_preferences_accept,
    "decline": build_preferences_decline,
    "remove": build_preferences_remove,
}
HELP = {
    "accept": "Yes: apply a proposal to every draft of this project",
    "decline": f"Not now: hide a proposal until {AGAIN} more such choices are made",
    "remove": "Take back a preference in force",
}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} preferences",
        description="Style preferences proposed from the findings you keep dismissing or fixing "
        "across drafts. None applies until you accept it.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="The proposals, then the preferences in force")
    for command, text in HELP.items():
        sub.add_parser(command, help=text).add_argument("id", help="As `list` prints it")
    for each in sub.choices.values():
        each.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def _build(args: argparse.Namespace) -> PreferencesPayload:
    if args.command == "list":
        return build_preferences_list()
    if args.command == "accept":
        return build_preferences_accept(args.id)
    if args.command == "decline":
        return build_preferences_decline(args.id)
    return build_preferences_remove(args.id)


def render_text(payload: PreferencesPayload) -> str:
    asked = [f"{row['id']}  {row['says']} {row['asks']}\n" for row in payload["proposals"]]
    in_force = [f"{row['id']}  {row['says']}\n" for row in payload["preferences"]]
    parts = [("Proposals", asked), ("Preferences", in_force)]
    shown = [f"{title}\n{''.join(lines)}" for title, lines in parts if lines]
    return "\n".join(shown) or "No preferences, and nothing to propose.\n"


RENDERS = {mode: render_text for mode in BUILDS}  # pylint: disable=invalid-name


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        f"draft preferences {args.command}",
        partial(_build, args),
        RENDERS[args.command],
        as_json=args.json,
    )
