"""`figure new`: its parser and text."""

import argparse
from pathlib import Path

from chitragupta.core.figure._commands import BrokenInstall, FigureNewPayload, build_figure_new
from chitragupta.core.figure._new import Refused
from chitragupta.cli.figure.sync import report

BUILD = build_figure_new  # pylint: disable=invalid-name


def add_parser(verbs) -> None:
    new = verbs.add_parser("new", help="start a figure from a layout's scaffold")
    new.add_argument("figures_dir", type=Path, help="the draft's figures/ directory")
    new.add_argument("name", help="the figure's file stem, e.g. flow for flow.tex")
    # Not `choices=`: that reads every scaffold at parser build, so one unreadable
    # file would break `sync` and `check` too. `figure new` refuses unknown ids itself.
    new.add_argument("--layout", required=True, help="the scaffold's layout id, e.g. pipeline")
    new.add_argument("--json", action="store_true", help="print the result as JSON")


def render_text(payload: FigureNewPayload) -> str:
    layout = payload["layout"]
    if payload["twin_written"]:
        twin = f"created  {payload['twin']}   (from {layout})"
    else:
        twin = f"no twin  {layout} ships no .txt twin; write {payload['twin']}"
    return f"created  {payload['figure']}   (from {layout})\n{twin}\n" + report([payload["sync"]])


def run(args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    return run_payload(
        "figure new",
        lambda: build_figure_new(args.figures_dir, args.name, args.layout),
        render_text,
        as_json=args.json,
        refusals={Refused: ("figure new: ", "stderr"), BrokenInstall: ("figure new: ", "stderr")},
        catch=(Refused, BrokenInstall),
    )
