"""`figure new`: its parser and handler."""

import argparse
import sys
from pathlib import Path

from chitragupta.core.figure._block import House
from chitragupta.core.figure._new import Refused, new_figure
from chitragupta.cli.figure.sync import _print


def add_parser(verbs) -> None:
    new = verbs.add_parser("new", help="start a figure from a layout's scaffold")
    new.add_argument("figures_dir", type=Path, help="the draft's figures/ directory")
    new.add_argument("name", help="the figure's file stem, e.g. flow for flow.tex")
    # Not `choices=`: that reads every scaffold at parser build, so one unreadable
    # file would break `sync` and `check` too. `figure new` refuses unknown ids itself.
    new.add_argument("--layout", required=True, help="the scaffold's layout id, e.g. pipeline")


def _new(args: argparse.Namespace, house: House) -> int:
    try:
        created = new_figure(args.figures_dir, args.name, args.layout, house)
    except Refused as exc:
        print(f"figure new: {exc}", file=sys.stderr)
        return 2
    except (OSError, UnicodeDecodeError) as exc:
        print(f"figure new: {exc}. `chitragupta doctor` checks the install.", file=sys.stderr)
        return 2
    print(f"created  {created.figure}   (from {args.layout})")
    if created.twin:
        print(f"created  {created.twin}   (from {args.layout})")
    else:
        twin = created.figure.with_suffix(".txt")
        print(f"no twin  {args.layout} ships no .txt twin; write {twin}")
    _print([created.sync])
    return 0
