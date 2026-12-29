"""`draft style-notes`: what one example paper's prose does, per citekey."""

import argparse
import sys
from functools import partial

from chitragupta.cli.draft._written import written_line
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.style.notes import (
    StyleNotesError,
    StyleNotesShowPayload,
    StyleNotesWritePayload,
    build_style_notes_show,
    build_style_notes_write,
)
from chitragupta.core.progname import prog_for

BUILDS = {"write": build_style_notes_write, "show": build_style_notes_show}  # pylint: disable=invalid-name

REFUSALS = {StyleNotesError: ("[error] ", "stderr")}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} style-notes",
        description="A note on one example paper's prose, cached beside a "
        "fingerprint of its parsed text.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_write = sub.add_parser("write", help="Record a note for one citekey, read from stdin")
    p_write.add_argument("citekey")
    p_write.add_argument("--json", action="store_true", help="Machine-readable output")

    p_show = sub.add_parser("show", help="Print the recorded note, if any, and its staleness")
    p_show.add_argument("citekey")
    p_show.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    note = sys.stdin.read() if args.command == "write" else None
    return run(
        f"draft style-notes {args.command}",
        partial(_build, args, note),
        RENDERS[args.command],
        as_json=getattr(args, "json", False),
        refusals=REFUSALS,
        catch=(StyleNotesError,),
    )


def _build(
    args: argparse.Namespace, note: str | None
) -> StyleNotesWritePayload | StyleNotesShowPayload:
    if note is None:
        return build_style_notes_show(args.citekey)
    return build_style_notes_write(args.citekey, note)


def render_write(payload: StyleNotesWritePayload) -> str:
    return written_line(payload)


def render_show(payload: StyleNotesShowPayload) -> str:
    citekey = payload["citekey"]
    if payload["state"] == "missing":
        return f"no style note recorded for {citekey}\n"
    note = " [STALE -- re-parsed since this was written]" if payload["state"] == "stale" else ""
    return f"{citekey}{note}: {payload['note']}\n"


RENDERS = {"write": render_write, "show": render_show}  # pylint: disable=invalid-name
