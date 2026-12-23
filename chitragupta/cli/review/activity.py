"""`review activity`: one line per draft -- last change, step, gate, agenda and which review
reports are older than the draft.
"""

import argparse
from datetime import date

from chitragupta.cli import _run
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.review.activity import ActivityRow, ReviewActivityPayload, build_activity

BUILD = build_activity  # pylint: disable=invalid-name

_HEADER = ("changed", "draft", "step", "gate", "agenda", "reviews")


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(description="One row per draft: what changed and what is stale.")
    parser.epilog = (
        "Examples:\n"
        "$ python -m chitragupta.review activity\n"
        "$ python -m chitragupta.review activity --since 2026-11-01 --stale\n"
        "$ python -m chitragupta.review activity --draft survey --json"
    )
    parser.add_argument("--since", help="Only drafts changed on or after this date, YYYY-MM-DD")
    parser.add_argument("--draft", help="A draft's dossier path, or part of it")
    parser.add_argument(
        "--stale",
        action="store_true",
        help="Only drafts with a review report older than the draft",
    )
    parser.add_argument("--limit", type=int, default=50, help="At most this many rows (default 50)")
    parser.add_argument(
        "--json", action="store_true", help="Print the rows as JSON instead of as text"
    )
    return parser


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _run.run(
        "review activity",
        lambda: build_activity(
            since=args.since, draft=args.draft, stale=args.stale, limit=args.limit
        ),
        render_text,
        as_json=args.json,
    )


def _changed(row: ActivityRow) -> str:
    day = row["last_change"]["date"]
    if day is None:
        return "-"
    day_of = date.fromisoformat(day)
    return f"{day_of.day} {day_of:%b}" + ("*" if row["last_change"]["source"] == "file" else "")


def _gate(row: ActivityRow) -> str:
    if row["gate"] is None:
        return "-"
    return "pass" if row["gate"] == "pass" else f"FAIL {row['gate_failures']}"


def _agenda(row: ActivityRow) -> str:
    if row["open_items"] is None:
        return "-"
    return f"{row['open_items']} open" + (" (stale)" if row["agenda_stale"] else "")


def _reviews(row: ActivityRow) -> str:
    if not row["reports"]:
        return "none"
    if not row["stale_reports"]:
        return f"{len(row['reports'])} current"
    stale = ", ".join(report["kind"] for report in row["reports"] if report["stale"])
    return f"{row['stale_reports']} of {len(row['reports'])} stale: {stale}"


def _summary(payload: ReviewActivityPayload) -> str:
    filters, summary = payload["filters"], payload["summary"]
    asked = [f"changed since {filters['since']}"] if filters["since"] else []
    asked += [f"matching {filters['draft']!r}"] if filters["draft"] else []
    asked += ["with a stale review"] if filters["stale"] else []
    head = f"{summary['shown']} of {payload['total']} drafts"
    tail = (
        f" ({summary['with_stale']} with a stale review, "
        f"{summary['gate_failing']} failing the gate)"
    )
    return " ".join([head, *asked]) + tail


def render_text(payload: ReviewActivityPayload) -> str:
    rows = payload["rows"]
    if not rows:
        return _summary(payload) + "\n"
    table = [_HEADER] + [
        (_changed(r), r["dossier"], r["step"] or "-", _gate(r), _agenda(r), _reviews(r))
        for r in rows
    ]
    widths = [max(len(line[i]) for line in table) for i in range(len(_HEADER) - 1)]
    lines = [
        "  ".join(cell.ljust(width) for cell, width in zip(line, widths)) + "  " + line[-1]
        for line in table
    ]
    footer = ["", "Stale = report older than the draft file. This view changes nothing."]
    if any(r["last_change"]["source"] == "file" for r in rows):
        footer.insert(1, "* date from the draft file; no newer revisions.md entry.")
    return "\n".join([_summary(payload), "", *lines, *footer]) + "\n"
