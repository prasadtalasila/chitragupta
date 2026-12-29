"""`review authorship`: who wrote the words, equations, code blocks and figures of a draft."""

import argparse
from functools import partial

from chitragupta.cli._run import DEFAULT_STYLE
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
    return _emit.report_parser(
        parser,
        "Report who wrote the words, equations, code and figures of a draft.",
        draft="Path to the draft",
        printed="report",
    )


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
