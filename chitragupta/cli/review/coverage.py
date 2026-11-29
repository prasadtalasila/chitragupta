"""`review coverage`: whether a draft cites what retrieval surfaces for its queries."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.review.citation_coverage import (
    CITED_OUTSIDE_CANDIDATES,
    UNCITED_CANDIDATES,
    CoveragePayload,
    CoverageReport,
    build_coverage,
)

BUILD = build_coverage  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, hung off the subparser chitragupta/cli/review/ created."""
    if parser is None:
        parser = ClickParser(
            description="Report whether a draft cites the sources retrieval surfaces for a query.",
        )
    parser.add_argument("draft", help="Path to the draft to check")
    parser.add_argument(
        "--query",
        action="append",
        required=True,
        dest="queries",
        help="A retrieval query to check coverage for (repeatable)",
    )
    parser.add_argument("--k", type=int, default=5, help="Top-k results per query (default: 5)")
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


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _emit.run(
        args.draft,
        lambda draft: build_coverage(
            draft,
            args.queries,
            k=args.k,
            formats=_emit.formats(args),
            record_json=args.json,
            write=args.write,
        ),
        render_report,
        as_json=args.json,
    )


def render_text(payload: CoveragePayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(report: CoverageReport) -> str:
    lines = [f"Citation coverage for {report['draft']}", f"Queries: {report['queries']}"]
    corrections = report.get("corrections", {})
    if corrections:
        lines.append("Spelling corrections:")
        lines += [f"  - {query}: {added}" for query, added in corrections.items()]
    findings = report["findings"]
    if report["coverage_pct"] is None:
        lines.append("No candidates found for any query -- nothing to compare against.")
    else:
        lines.append(
            f"Coverage: {report['coverage_pct']:.0f}% "
            f"({report['cited_candidates_total']}/{report['candidates_total']} "
            "retrieved candidates cited)"
        )
        uncited = [f for f in findings if f["status"] == UNCITED_CANDIDATES]
        if uncited:
            lines.append("Retrieved but not cited:")
            lines += [f"  - {f['citekey']}: {f['title']}" for f in uncited]
    outside = [f for f in findings if f["status"] == CITED_OUTSIDE_CANDIDATES]
    if outside:
        lines.append("Cited but not surfaced by these queries (not necessarily a problem):")
        lines += [f"  - {f['citekey']}" for f in outside]
    return "\n".join(lines) + "\n"
