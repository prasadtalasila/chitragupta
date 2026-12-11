"""`python -m chitragupta.draft diff`: the change report, then the redline.

The builder is `chitragupta/core/draft/draft_diff/_command.py`. Both lines
of output print as their events arrive, so a failed redline still leaves
the report on stdout above its `[error]` line.
"""

import argparse
import json
from collections.abc import Mapping
from functools import partial
from typing import Any

from chitragupta.cli.help_format import ClickParser
from chitragupta.core import config
from chitragupta.core.draft import render_output
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._versions import VersionError
from chitragupta.core.draft.draft_diff._command import (
    REDLINE,
    REPORT,
    DiffPayload,
    DiffRefused,
    build_diff,
)
from chitragupta.core.draft.draft_diff._report import markdown
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import Refusal

BUILD = build_diff  # pylint: disable=invalid-name

# Each said as one `[error]` line, like every drafting-layer refusal.
CATCH = (
    DiffRefused,
    VersionError,
    DossierError,
    config.OutsideContentDir,
    render_output.MissingBinary,
)
REFUSALS = {Refusal: ("[error] ", "stderr")}


def _build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} diff",
        description=(
            "What changed in a draft since a snapshot: a change report, "
            "and with --format pdf a redline. A review copy, never a deliverable."
        ),
    )
    parser.add_argument("draft", help="The draft, under content/drafts/")
    parser.add_argument(
        "--against",
        metavar="REF",
        help=(
            "A snapshot number, label or directory name, or a file (default: the latest snapshot)"
        ),
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=("md", "pdf"),
        default="md",
        help="md writes the report; pdf adds a redline PDF (default: md)",
    )
    parser.add_argument(
        "--json", action="store_true", help="Print the report as JSON instead of Markdown"
    )
    return parser


def _print_report(event: Mapping[str, Any], *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(event["report"], indent=2, ensure_ascii=False))
    else:
        print(markdown(event["report"]), end="")


def _print_redline(event: Mapping[str, Any], *, as_json: bool) -> None:
    from chitragupta.cli._run import stream

    # On stderr under --json, so what stdout carries still parses.
    print(event["redline"], file=stream("stderr" if as_json else "stdout"))


def main(argv: list[str] | None = None) -> int:
    """Exit 0 when the report is written (including "No changes."), 1 on
    any refusal or failed redline; argparse's 2 for a bad invocation."""
    args = _build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        "draft diff",
        lambda: build_diff(args.draft, args.against, args.output_format),
        lambda _payload: "",
        as_json=args.json,
        refusals=REFUSALS,
        catch=CATCH,
        progress={
            REPORT: partial(_print_report, as_json=args.json),
            REDLINE: partial(_print_redline, as_json=args.json),
        },
        shown_by=REPORT,
    )


def render_text(payload: DiffPayload) -> str:
    """Everything `main` prints on stdout without `--json`."""
    redline = "" if payload["redline"] is None else f"{payload['redline']}\n"
    return f"{markdown(payload)}{redline}"
