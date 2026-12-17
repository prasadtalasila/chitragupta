"""`python -m chitragupta.draft book`'s one command, `assemble`, and its argparse tree.

The work is `core/draft/book/_run.py`'s `build_book_assemble`; this module
parses, prints each step as it ends, and prints the payload's tail.
"""

import argparse
from collections.abc import Iterator
from functools import partial

from chitragupta.cli._run import run as run_command
from chitragupta.cli._run import render_event as render_notice
from chitragupta.cli._run import run_lines
from chitragupta.cli.draft._book_run import Mode
from chitragupta.cli.draft._book_run import run as run_mode
from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of, write
from chitragupta.cli.help_format import ClickParser
from chitragupta.core import events
from chitragupta.core.draft.book._run import build_book_assemble
from chitragupta.core.draft.book._status_command import BookStatusPayload, build_book_status
from chitragupta.core.draft.book._types import STEP, AssemblePayload
from chitragupta.core.draft.spec import SpecError
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import Refusal

_BOOK_HELP = "The book's directory under content/drafts/"
_MARKS = {"ok": "ok", "warn": "warn", "failed": "FAILED", "skipped": "skipped"}
_REFUSALS = {Refusal: ("[error] ", "stderr")}


def _step_lines(event: events.Event) -> str:
    step = event["step"]
    if step["state"] in ("running", "pending"):
        return ""
    head = f"  [{step['number']}/10] {_MARKS[step['state']]:<7} {step['title']}"
    text = head + (f": {step['summary']}" if step["summary"] else "") + "\n"
    return text + "".join(f"            {line}\n" for line in step["lines"])


def _show_step(event: events.Event) -> None:
    write([out(_step_lines(event))])


def render_event(event: events.Event) -> None:
    if event.get("kind") == STEP:
        _show_step(event)
    else:
        render_notice(event)


def render_text(payload: AssemblePayload) -> str:
    stopped = payload["stopped_at"]
    if stopped is None:
        return f"\nAssembled. Everything is under {payload['folder']}/\n"
    step = next(each for each in payload["steps"] if each["id"] == stopped["step"])
    return f"\nStopped at step {step['number']}, {step['title']}: {stopped['message']}\n"


def status_lines(payload: BookStatusPayload) -> Iterator[Line]:
    run = payload["assembly"]
    if run is None:
        yield out(f"No assembly has run for {payload['book']}.\n")
        return
    ended = f", ended {run['ended']}" if run["ended"] else ""
    yield out(f"Assembly {run['state']}: started {run['started']}{ended}.\n")
    for step in run["steps"]:
        yield out(_step_lines({"step": step}))
    if run["stopped_at"]:
        yield out(f"Stopped at {run['stopped_at']['step']}: {run['stopped_at']['message']}\n")
    for built in run["files"]:
        yield out(f"  {built['path']}\n")


def render_status(payload: BookStatusPayload) -> str:
    return stdout_of(status_lines(payload))


BUILDS = {"assemble": build_book_assemble, "status": build_book_status}  # pylint: disable=invalid-name
RENDERS = {"assemble": render_text, "status": render_status}  # pylint: disable=invalid-name
STATUS = Mode(
    build=lambda a: build_book_status(a.book),
    lines=status_lines,
    refusals={SpecError: ("[error] ", "stderr")},
)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} book",
        description="What is built from a signed outline and its accepted units. "
        "Writes under content/rendered/ and content/specs/.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    assemble = sub.add_parser(
        "assemble",
        help="Compose, gate and build the book, and cut it per chapter, in ten steps",
    )
    assemble.add_argument("book", help=_BOOK_HELP)
    assemble.add_argument(
        "--author",
        help="The author for this build only; the outline's `- author:` line is not changed",
    )
    assemble.add_argument(
        "--no-pdf", dest="pdf", action="store_false", help="Stop after book.tex: no PDF, no split"
    )
    assemble.add_argument(
        "--style", action="store_true", help="Also run the style check on every chapter (advisory)"
    )
    assemble.add_argument(
        "--verbatim",
        action="store_true",
        help="Also run the verbatim scan on every chapter (advisory, slow)",
    )
    assemble.add_argument(
        "--json",
        action="store_true",
        help="Machine-readable output: JSON Lines, each step as it ends and then the result",
    )
    status = sub.add_parser("status", help="What the last assembly of the book did and built")
    status.add_argument("book", help=_BOOK_HELP)
    status.add_argument(
        "--json", action="store_true", help="Machine-readable, for a skill or a page to read"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "status":
        return run_mode("draft book status", STATUS, args)
    options = {
        "book": args.book,
        "author": args.author,
        "pdf": args.pdf,
        "style": args.style,
        "verbatim": args.verbatim,
    }
    if args.json:
        run = partial(run_lines, build_book_assemble, options)
    else:
        build = partial(build_book_assemble, **options, on_event=render_event)
        run = partial(
            run_command,
            "draft book assemble",
            build,
            render_text,
            catch=tuple(_REFUSALS),
        )
    return run(refusals=_REFUSALS)
