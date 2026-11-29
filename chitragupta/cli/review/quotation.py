"""`review quotation`: whether each quoted span appears in the source it is attributed to."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.review._quotation_render import body
from chitragupta.core.review.quotation import QuotationPayload, QuotationReport, build_quotation

BUILD = build_quotation  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, hung off the subparser chitragupta/cli/review/ created."""
    if parser is None:
        parser = ClickParser(
            description="Check each quoted span against the source it is attributed to.",
        )
    parser.add_argument("draft", help="Path to the draft to check")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the verdicts as JSON instead of as text. "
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
    return _emit.run(
        args.draft,
        lambda draft: build_quotation(
            draft, formats=_emit.formats(args), record_json=args.json, write=args.write
        ),
        render_report,
        as_json=args.json,
    )


def render_text(payload: QuotationPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(report: QuotationReport) -> str:
    lines = [f"Quotation integrity: {report['draft']}", "", *body(report)]
    return "\n".join(lines).rstrip() + "\n"
