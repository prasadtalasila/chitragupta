"""`review results`: what every check's filed report found, in a sentence each."""

import argparse
from pathlib import Path

from chitragupta.cli import _run
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.review._result_findings import CheckFinding
from chitragupta.core.review.results_view import (
    CheckResult,
    OtherReport,
    ReviewResultsPayload,
    build_results,
)

BUILD = build_results  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(description="What every check of a draft last found.")
    parser.epilog = (
        "Examples:\n"
        "$ %(prog)s content/drafts/<topic>/<stem>.md\n"
        "$ %(prog)s content/drafts/<topic>/<stem>.md --aid uncited"
    )
    parser.add_argument("draft", help="Path to the draft")
    parser.add_argument("--aid", help="Also list this check's findings, such as uncited")
    parser.add_argument(
        "--json", action="store_true", help="Print the results as JSON instead of as text"
    )
    return parser


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _run.run(
        "review results",
        lambda: build_results(Path(args.draft), aid=args.aid),
        render_text,
        as_json=args.json,
    )


def _filed(check: CheckResult | OtherReport) -> str:
    if check["modified"] is None:
        return ""
    old = ", older than the draft" if check["stale"] else ""
    if check.get("aid") == "reader":
        when = f"read {check['read'][:10]}" if check["read"] else f"filed {check['modified'][:10]}"
        return f" ({when}{', stale for at least one card' if old else ''})"
    return f" (filed {check['modified'][:10]}{old})"


def _finding(finding: CheckFinding) -> str:
    where = [f"line {finding['line']}"] if finding["line"] is not None else []
    where += [f"§ {finding['section']}"] if finding["section"] else []
    where += [f"[@{finding['citekey']}]"] if finding["citekey"] else []
    lines = [
        ", ".join(where),
        f"> {' '.join(finding['text'].split())}" if finding["text"] else "",
        finding["note"] or "",
    ]
    return "\n".join(f"      {line}" for line in lines if line)


def _check(check: CheckResult) -> str:
    slow = " (slow)" if check["slow"] else ""
    said = check["said"] or "Not run yet."
    lines = [f"  {check['aid']}{slow}: {said}{_filed(check)}"]
    lines += [f"      {words}" for words in (check["needs"], check["chosen"]) if words]
    return "\n".join([*lines, *(_finding(finding) for finding in check["findings"])])


def _others(reports: list[OtherReport]) -> list[str]:
    if not reports:
        return []
    listed = [f"  {report['kind']}{_filed(report)}" for report in reports]
    return ["", "Also filed, by no check of this draft:", *listed]


def render_text(payload: ReviewResultsPayload) -> str:
    return "\n".join(
        [
            f"Checks of {payload['draft']}, from the reports on disk. Nothing was run.",
            "",
            *(_check(check) for check in payload["checks"]),
            *_others(payload["others"]),
            "",
            "Each report is evidence for you to weigh, never a verdict.",
            "",
        ]
    )
