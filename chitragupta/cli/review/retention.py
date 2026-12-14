"""`review retention`: how much of each agent run's text is still in the draft."""

import argparse
from functools import partial

from chitragupta.cli._run import DEFAULT_STYLE
from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review._retention_render import table
from chitragupta.core.review.retention import RetentionPayload, RetentionReport, build_retention

BUILD = build_retention  # pylint: disable=invalid-name

REFUSALS = {UsageRefused: DEFAULT_STYLE}


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, hung off the subparser chitragupta/cli/review/ created."""
    if parser is None:
        parser = ClickParser(
            description="Report how much of each agent run's text is still in the draft.",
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
        partial(build_retention, formats=_emit.formats(args), write=args.write),
        render_report,
        as_json=args.json,
        refusals=REFUSALS,
    )


def render_text(payload: RetentionPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(report: RetentionReport) -> str:
    if not report["rows"]:
        return f"Retention for {report['draft']}: no agent-run text to measure.\n"
    lines = [f"Retention for {report['draft']}", *table(report), report["counted"]]
    return "\n".join(lines) + "\n"
