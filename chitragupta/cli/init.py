"""`chitragupta init [DIR] [--force] [--dry-run] [--agent NAME]`: scaffold a project."""

import argparse
import sys
from pathlib import Path

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.init import (
    AGENT_TREES,
    DEFAULT_AGENTS,
    InitPayload,
    ScaffoldSourceMissing,
    ScaffoldTargetUnsafe,
    build_init,
)
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import Refusal

BUILD = build_init  # pylint: disable=invalid-name

# Not `description=__doc__` (#152, tests/cli/test_cli_help_is_short.py).
DESCRIPTION = (
    "Scaffold a project directory -- config.toml, .claude/, "
    "papers/, content/, assets/, the prose docs, and each --agent's launcher."
)

REFUSALS = {Refusal: ("[error] ", "stderr")}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=prog_for("init"), description=DESCRIPTION)
    parser.add_argument(
        "dir", nargs="?", default=".", type=Path, help="Where to write the project (default: .)"
    )
    parser.add_argument(
        "--force", action="store_true", help="Overwrite existing files, named one by one"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Print the tree that would be written; write nothing"
    )
    parser.add_argument(
        "--agent",
        action="append",
        choices=sorted(AGENT_TREES),
        dest="agents",
        help="Harness to set up (default: claude); repeat for several",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    from chitragupta.cli._run import run

    return run(
        "init",
        lambda: build_init(
            args.dir,
            force=args.force,
            dry_run=args.dry_run,
            agents=tuple(args.agents or DEFAULT_AGENTS),
        ),
        render_text,
        refusals=REFUSALS,
        catch=(ScaffoldSourceMissing, ScaffoldTargetUnsafe),
    )


def render_text(payload: InitPayload) -> str:
    return "".join(f"{line}\n" for line in payload["report"])
