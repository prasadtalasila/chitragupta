"""`review support`: whether the cited source entails the claim citing it."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.refusals import ToolMissing
from chitragupta.core.review.claim_support import (
    SupportFinding,
    SupportPayload,
    SupportReport,
    build_support,
)

BUILD = build_support  # pylint: disable=invalid-name

REFUSALS = {ToolMissing: ("support: not run -- ", "stderr")}


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(
            description="Does the cited source actually entail the claim citing it?",
        )
    parser.add_argument("draft", help="Path to the draft to check")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the findings as JSON instead of as text. "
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


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    """Exits 0 even when the enrichment layer is not installed: an unbuilt
    optional check is not a failure."""
    return _emit.run(
        args.draft,
        lambda draft: build_support(
            draft, formats=_emit.formats(args), record_json=args.json, write=args.write
        ),
        render_report,
        as_json=args.json,
        refusals=REFUSALS,
    )


def render_text(payload: SupportPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def _finding_line(finding: SupportFinding) -> str:
    if finding["note"]:
        return f"  n/a  line {finding['line']} [@{finding['citekey']}]: {finding['note']}"
    return (
        f"  {finding['score']:.0%} line {finding['line']} "
        f"[@{finding['citekey']}]: {finding['claim']}"
    )


def render_report(report: SupportReport) -> str:
    """A flat list, one line per citation; every unscoreable citekey
    already has an `n/a` line, so the reasons are not listed again."""
    lines = [
        f"Claim support in {report['draft']}",
        f"{report['scored']} citations scored, {len(report['unscoreable'])} not scored",
        *(_finding_line(finding) for finding in report["findings"]),
    ]
    return "\n".join(lines) + "\n"
