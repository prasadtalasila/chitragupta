"""`review authorship`: who wrote the words, equations, code blocks and figures of a draft."""

import argparse
from functools import partial

from chitragupta.cli._run import DEFAULT_STYLE
from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.draft.authorship._files import JournalRefused
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review._authorship_render import declared_line, table
from chitragupta.core.review.authorship import (
    AuthorshipPayload,
    AuthorshipReport,
    build_authorship,
)

BUILD = build_authorship  # pylint: disable=invalid-name

REFUSALS = {UsageRefused: DEFAULT_STYLE, JournalRefused: DEFAULT_STYLE}


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, hung off the subparser chitragupta/cli/review/ created."""
    if parser is None:
        parser = ClickParser(
            description="Report who wrote the words, equations, code and figures of a draft.",
        )
    parser.add_argument("draft", help="Path to the draft")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the report as JSON instead of as text. "
        "--write files it beside the report either way.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Also write the report to content/review/, mirroring the "
        "draft's path. Off by default: printing is the usual use.",
    )
    _emit.add_formats(parser)
    return parser


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _emit.run(
        args.draft,
        partial(build_authorship, formats=_emit.formats(args), write=args.write),
        render_report,
        as_json=args.json,
        refusals=REFUSALS,
    )


def render_text(payload: AuthorshipPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(report: AuthorshipReport) -> str:
    line = declared_line(report["rows"])
    lines = [f"Authorship for {report['draft']}", *table(report["rows"]), *([line] if line else [])]
    return "\n".join([*lines, report["counted"]]) + "\n"
