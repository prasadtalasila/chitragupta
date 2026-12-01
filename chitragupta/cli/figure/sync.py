"""`figure sync`'s parser and text, and the report `new` ends with."""

import argparse
from collections import Counter
from pathlib import Path

from chitragupta.core.figure._commands import (
    BrokenInstall,
    FigureSyncPayload,
    SyncOutcome,
    build_figure_sync,
)

BUILD = build_figure_sync  # pylint: disable=invalid-name


def add_parser(verbs) -> None:
    sync = verbs.add_parser("sync", help="stamp, refresh and report the block in figure files")
    sync.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="files or directories (default: content/drafts/**/figures/*.tex)",
    )
    sync.add_argument(
        "--check", action="store_true", help="write nothing; exit 1 if any file is not current"
    )
    sync.add_argument("--json", action="store_true", help="print the result as JSON")


def report(outcomes: list[SyncOutcome]) -> str:
    """One line per file that is not current, its detail indented under
    it, then a count of each action."""
    lines = []
    for outcome in outcomes:
        if outcome["action"] != "current":
            lines.append(f"{outcome['action']:<10} {outcome['path']}")
            lines += [f"    {line}" for line in outcome["detail"].splitlines()]
    counts = Counter(o["action"] for o in outcomes)
    lines.append("figure sync: " + ", ".join(f"{n} {a}" for a, n in sorted(counts.items())))
    return "".join(f"{line}\n" for line in lines)


def render_text(payload: FigureSyncPayload) -> str:
    if not payload["outcomes"]:
        return "figure sync: no figure files found\n"
    return report(payload["outcomes"])


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    return run_payload(
        "figure sync",
        lambda: build_figure_sync(args.paths, check=args.check),
        render_text,
        as_json=args.json,
        refusals={BrokenInstall: ("figure sync: ", "stderr")},
        catch=(BrokenInstall,),
    )
