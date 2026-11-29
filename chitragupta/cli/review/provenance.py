"""`review provenance`: what in each cited source supports the claim citing it."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.review.citation_provenance import (
    ProvenancePayload,
    ProvenanceReport,
    build_provenance,
)

BUILD = build_provenance  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, hung off the subparser chitragupta/cli/review/ created."""
    if parser is None:
        parser = ClickParser(
            description="Report what in each cited source supports the claim citing it.",
        )
    parser.add_argument("draft", help="Markdown draft to check")
    _emit.add_formats(parser)
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the findings as JSON instead of just the "
        "written-files summary. The .json sibling is filed "
        "beside the Markdown report either way.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    """`--json` only decides stdout, moving the written-files summary to
    stderr so `provenance --json > findings.json` stays valid JSON."""
    return _emit.run(
        args.draft,
        lambda draft: build_provenance(draft, formats=_emit.formats(args), record_json=args.json),
        render_report,
        as_json=args.json,
    )


def render_text(payload: ProvenancePayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(_report: ProvenanceReport) -> str:
    return ""
