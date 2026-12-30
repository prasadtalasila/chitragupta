"""`review reader`: what an agent found reading a draft as the reader on a card."""

import argparse
from functools import partial

from chitragupta.cli import _run
from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core import review
from chitragupta.core.review.reader import (
    MAX_CORRECTIONS,
    MAX_WORDING,
    STALE,
    BriefPayload,
    ReaderPayload,
    build_reader,
    build_reader_brief,
    counts,
)
from chitragupta.core.review.reader.saved import replaces
from chitragupta.core.wording import counted, one_line

BUILDS = {"reader": build_reader, "brief": build_reader_brief}  # pylint: disable=invalid-name

# The webapp's agent stream cuts a command's output at 16 KiB, so the lists are cut here and the
# report holds the rest.
MAX_LINES = 20
MAX_LINE = 200

EPILOG = f"""\
Examples:
$ %(prog)s content/drafts/<topic>/<stem>.md
$ %(prog)s content/drafts/<topic>/<stem>.md --card <name> --brief
$ %(prog)s content/drafts/<topic>/<stem>.md --card <name>

An agent does the reading. With --card, a reader.json waiting in the draft's
dossier is checked, filed and deleted; with none, the filed report is printed:
{{"card": "<the card the draft was read as>",
 "section": "<heading's title, or null for the whole draft>",
 "line": <the heading's line; needed only when two headings share the title>,
 "as_read": "<what --brief printed after `Text as read:`>",
 "findings": [{{"kind": "wording", "term": "...", "quote": "...", "rule": "...",
               "why": "...", "fix": "..."}}],
 "glossary": [{{"term": "...", "unit": "<an earlier chapter's id>",
               "sentence": "...", "definition": "..."}}]}}

as_read: optional; it lets the report say that the draft was edited meanwhile.
card: optional; a file written for another card is refused and left where it is.
kind: wording or correction. quote: words copied from anywhere in the draft,
long enough to appear once. rule: the card line a wording finding breaks. term:
the term it is about, if any. glossary: a term an earlier chapter explains and
its own glossary lacks. A read keeps its first {MAX_WORDING} wording findings and
{MAX_CORRECTIONS} corrections. No finding changes the draft.
"""


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(description="A draft read as the reader on a card.")
    parser.epilog = EPILOG
    parser.add_argument("draft", help="Path to the draft")
    parser.add_argument("--card", help="The reader card, as `profile card list` prints it")
    parser.add_argument(
        "--alone",
        action="store_true",
        help="Read a chapter as if it stood by itself, with nothing taught by earlier ones",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--brief",
        action="store_true",
        help="Print the card with the terms earlier chapters taught, and file nothing",
    )
    mode.add_argument(
        "--move-to",
        metavar="NEW_CARD",
        help="Give this draft's findings for --card, with their dismissals, to a copy of it",
    )
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    _emit.add_formats(parser)
    return parser


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    if args.brief:
        build = partial(build_reader_brief, args.draft, card=args.card, alone=args.alone)
        return _run.run("review reader", build, _brief, as_json=args.json)
    build = partial(
        build_reader,
        args.draft,
        card=args.card,
        alone=args.alone,
        move_to=args.move_to,
        formats=_emit.formats(args),
    )
    return _run.run("review reader", build, render_text, as_json=args.json)


def _brief(payload: BriefPayload) -> str:
    return payload["text"]


def _listed(title: str, lines: list[str]) -> list[str]:
    if not lines:
        return []
    cut = [line if len(line) <= MAX_LINE else f"{line[:MAX_LINE]}..." for line in lines]
    more = len(lines) - MAX_LINES
    return ["", title, *(f"  {line}" for line in cut[:MAX_LINES])] + (
        [f"  and {more} more"] if more > 0 else []
    )


def render_text(payload: ReaderPayload) -> str:
    lines = [f"Reader read-through: {payload['draft']}"]
    for state in payload["states"]:
        stale = f"; stale: {STALE[state['why']]}" if state["why"] else ""
        lines.append(f"  {state['card']}: {counts(state['card'], payload)}{stale}")
    if payload["gone"]:
        lines.append(f"  not shown: {counted(len(payload['gone']), 'finding')} on changed words")
    if payload["replaced"] is not None:
        lines.append(f"  The hand-over held no findings.{replaces(payload['replaced'])}")
    lines += _listed("Left out", [one_line(why) for why in payload["dropped"]])
    lines += _listed(
        "Glossary lines earlier chapters lack",
        [f"{g['term']} ({g['title']}): {g['definition']}" for g in payload["glossary"]],
    )
    report = review.report_path(payload["draft"], "reader")
    return "\n".join([*lines, "", f"Report: {report}"]) + "\n"


RENDERS = {"reader": render_text, "brief": _brief}  # pylint: disable=invalid-name
