"""`review coverage`: whether a draft cites what retrieval surfaces for its queries."""

import argparse
from functools import partial

from chitragupta.cli._run import DEFAULT_STYLE
from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.review.candidates import CoverageCard, best_query
from chitragupta.core.review.citation_coverage import (
    CITED_OUTSIDE_CANDIDATES,
    UNCITED_CANDIDATES,
    CoveragePayload,
    CoverageReport,
    build_coverage,
)

BUILD = build_coverage  # pylint: disable=invalid-name

REFUSALS = {UsageRefused: DEFAULT_STYLE, NotFound: DEFAULT_STYLE}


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
        dest="queries",
        help="A retrieval query to check coverage for (repeatable). Without "
        "one, the queries the draft's retrieval.md recorded",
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
    parser.add_argument(
        "--section",
        metavar="HEADING",
        help="Print a section's uncited candidates from the filed report, "
        "and what rejected.md already turned down there; every section "
        "with that heading is printed",
    )
    parser.add_argument(
        "--reject",
        metavar="CITEKEY",
        help="Record in rejected.md that this candidate was considered and left "
        "out; the draft is not changed",
    )
    parser.add_argument(
        "--reason",
        help="With --reject: why. Given for a key already rejected "
        "from the cards, it replaces that row's reason",
    )
    parser.add_argument(
        "--unreject",
        metavar="CITEKEY",
        help="Remove the rejected.md row --reject wrote for this key; a row "
        "written by hand is left alone",
    )
    _emit.add_formats(parser)
    return parser


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _emit.run(
        args.draft,
        partial(
            build_coverage,
            queries=args.queries,
            k=args.k,
            formats=_emit.formats(args),
            write=args.write,
            section=args.section,
            reject=args.reject,
            reason=args.reason,
            unreject=args.unreject,
        ),
        render_report,
        as_json=args.json,
        refusals=REFUSALS,
    )


def render_text(payload: CoveragePayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def _changed(report: CoveragePayload) -> list[str]:
    lines = [f"Rejected {key} in rejected.md" for key in report.get("rejected_now", [])]
    lines += [f"Gave {key} a reason in rejected.md" for key in report.get("reasoned_now", [])]
    lines += [f"Unrejected {key}" for key in report.get("unrejected_now", [])]
    return lines


def _section_lines(card: CoverageCard) -> list[str]:
    lines = [f"## {card['heading']} (line {card['line']}) · {len(card['to_judge'])} to judge"]
    for row in card["to_judge"]:
        lines.append(f"  {row['best_rank']}  {row['citekey']}  {best_query(card, row)}")
    if card["rejected"]:
        lines.append("Already rejected:")
        lines += [f"  {row['citekey']}  {row['reason']}" for row in card["rejected"]]
    return lines


def render_report(report: CoverageReport) -> str:
    flagged = _changed(report) + [
        line for card in report.get("sections", []) for line in _section_lines(card)
    ]
    if flagged:
        return "\n".join(flagged) + "\n"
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
