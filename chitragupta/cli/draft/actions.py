"""`draft actions`: the named actions a person runs on selected text."""

import argparse
from functools import partial

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.actions import (
    MAX_INSTRUCTION,
    MAX_NAME,
    ActionsPayload,
    build_actions_delete,
    build_actions_list,
    build_actions_save,
)
from chitragupta.core.progname import prog_for


BUILDS = {  # pylint: disable=invalid-name
    "list": build_actions_list,
    "save": build_actions_save,
    "delete": build_actions_delete,
}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} actions",
        description="The actions a person runs on selected text: three built in, and the ones "
        "this project saves in content/style/actions.json.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="The built-in actions, then the saved ones")
    p_save = sub.add_parser(
        "save", help="Save an action, or change a built-in one (a built-in's own name)"
    )
    p_save.add_argument("name", help=f"At most {MAX_NAME} characters, on one line")
    p_save.add_argument(
        "--instruction",
        required=True,
        help=f"What to do to the selected text, at most {MAX_INSTRUCTION} characters",
    )
    p_delete = sub.add_parser(
        "delete", help="Delete a saved action, or give a built-in one its first wording back"
    )
    p_delete.add_argument("name")
    for each in sub.choices.values():
        each.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def _build(args: argparse.Namespace) -> ActionsPayload:
    if args.command == "list":
        return build_actions_list()
    if args.command == "save":
        return build_actions_save(args.name, instruction=args.instruction)
    return build_actions_delete(args.name)


def render_text(payload: ActionsPayload) -> str:
    lines = []
    for row in payload["actions"]:
        kind = "changed" if row["changed"] else "built in" if row["built_in"] else "saved"
        lines.append(f"{row['id']} ({kind})\n  {row['instruction']}\n")
    return "".join(lines)


RENDERS = {mode: render_text for mode in BUILDS}  # pylint: disable=invalid-name


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        f"draft actions {args.command}",
        partial(_build, args),
        RENDERS[args.command],
        as_json=args.json,
    )
