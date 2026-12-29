"""`config get`: its parser and text."""

import argparse

from chitragupta.core.project_root import discover_setup_root
from chitragupta.core.settings.commands import ConfigGetPayload, build_config_get

BUILD = build_config_get  # pylint: disable=invalid-name


def add_parser(verbs) -> None:
    get = verbs.add_parser("get", help="one setting's value and what it does")
    get.add_argument("name", help="table.key, such as parser.backend")
    get.add_argument("--json", action="store_true", help="print the result as JSON")


def render_text(payload: ConfigGetPayload) -> str:
    found = payload["setting"]
    lines = [f"{found['name']} = {found['value'] or 'unset'}", f"  {found['help']}"]
    lines.append(f"  Default: {found['default'] or 'unset'}")
    if found["choices"]:
        lines.append(f"  Choices: {', '.join(found['choices'])}")
    if found["requires"]:
        lines.append(f"  Needs {found['requires']}, which is not installed.")
    if found["override"]:
        lines.append(f"  {found['override']} is set in the environment and overrides this.")
    return "\n".join([*lines, ""])


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    return run_payload(
        "config get",
        lambda: build_config_get(discover_setup_root(), args.name),
        render_text,
        as_json=args.json,
    )
