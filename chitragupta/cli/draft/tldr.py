"""`draft tldr`: a one-paragraph summary per citekey."""

import argparse
import sys
from functools import partial

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.tldr import (
    NOT_YET_PRINTED,
    TldrError,
    TldrShowPayload,
    TldrWritePayload,
    build_tldr_show,
    build_tldr_write,
)
from chitragupta.core.progname import prog_for

BUILDS = {"write": build_tldr_write, "show": build_tldr_show}  # pylint: disable=invalid-name

REFUSALS = {TldrError: ("[error] ", "stderr")}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} tldr",
        description="A one-paragraph summary per citekey, cached beside a "
        "fingerprint of its parsed text.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_write = sub.add_parser("write", help="Record a summary for one citekey, read from stdin")
    p_write.add_argument("citekey")
    p_write.add_argument("--json", action="store_true", help="Machine-readable output")

    p_show = sub.add_parser("show", help="Print the recorded summary, if any, and its staleness")
    p_show.add_argument("citekey")
    p_show.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    # Read here, before the ledger opens: a builder never reads stdin.
    summary = sys.stdin.read() if args.command == "write" else None
    return run(
        f"draft tldr {args.command}",
        partial(_build, args, summary),
        RENDERS[args.command],
        as_json=getattr(args, "json", False),
        refusals=REFUSALS,
        # `show` printed sorted keys before #1275 and keeps them.
        json_options={"sort_keys": args.command == "show"},
        catch=(TldrError,),
        not_yet_printed=NOT_YET_PRINTED,
    )


def _build(args: argparse.Namespace, summary: str | None) -> TldrWritePayload | TldrShowPayload:
    if summary is None:
        return build_tldr_show(args.citekey)
    return build_tldr_write(args.citekey, summary)


def render_write(payload: TldrWritePayload) -> str:
    return f"wrote {payload['path']}\n"


def render_show(payload: TldrShowPayload) -> str:
    """The one line `show` prints, per `source`, each naming the reader's
    next move (a re-parse fixes `unknown`, nothing fixes `none`)."""
    citekey = payload["requested"]
    if payload["source"] == "unknown":
        return (
            f"cannot tell whether {citekey} has an abstract: no structural passage "
            'sidecar. Re-parse it with `[parser].backend = "docling"`, which is '
            "what records reading order.\n"
        )
    if payload["source"] == "none":
        return f"abstract not available for {citekey}, and no TL;DR recorded\n"
    if payload["source"] == "abstract":
        return f"{citekey} [the authors' own abstract, no TL;DR recorded]: {payload['summary']}\n"
    note = " [STALE -- re-parsed since this was written]" if payload["stale"] else ""
    return f"{citekey}{note}: {payload['summary']}\n"


RENDERS = {"write": render_write, "show": render_show}  # pylint: disable=invalid-name
