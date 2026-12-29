"""`review quotation`: whether each quoted span appears in the source it is attributed to."""

import argparse
from functools import partial

from chitragupta.cli.review import _emit
from chitragupta.core.review._quotation_render import body
from chitragupta.core.review.quotation import QuotationPayload, QuotationReport, build_quotation

BUILD = build_quotation  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    return _emit.report_parser(
        parser,
        "Check each quoted span against the source it is attributed to.",
        draft="Path to the draft to check",
        printed="verdicts",
    )


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _emit.run(
        args.draft,
        partial(build_quotation, formats=_emit.formats(args), write=args.write),
        render_report,
        as_json=args.json,
    )


def render_text(payload: QuotationPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(report: QuotationReport) -> str:
    lines = [f"Quotation integrity: {report['draft']}", "", *body(report)]
    return "\n".join(lines).rstrip() + "\n"
