"""`config list`: its parser and text."""

import argparse

from chitragupta.core.project_root import discover_setup_root
from chitragupta.core.settings.commands import ConfigListPayload, build_config_list

BUILD = build_config_list  # pylint: disable=invalid-name


def add_parser(verbs) -> None:
    listing = verbs.add_parser("list", help="every setting, its value and its default")
    listing.add_argument("--json", action="store_true", help="print the result as JSON")


def render_text(payload: ConfigListPayload) -> str:
    lines = [
        f"{s['name']} = {s['value'] or 'unset'}  (default {s['default'] or 'unset'})"
        + (f"  [needs {s['requires']}, not installed]" if s["requires"] else "")
        for s in payload["settings"]
    ]
    lines += [f"unknown key, dropped by the next save: {name}" for name in payload["unknown"]]
    return "\n".join([*lines, ""])


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    return run_payload(
        "config list",
        lambda: build_config_list(discover_setup_root()),
        render_text,
        as_json=args.json,
    )
