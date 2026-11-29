"""`review union`: whether an assembled book carries every citekey its units do."""

import argparse

from chitragupta.cli._run import DEFAULT_STYLE
from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.refusals import Conflict, OutsideProject, UsageRefused
from chitragupta.core.review.citekey_union import (
    ASSEMBLED,
    UnionPayload,
    UnionReport,
    build_union,
)

BUILD = build_union  # pylint: disable=invalid-name

# `spec.SpecError` is an `OutsideProject`, `unit.UnitError` a `Conflict`.
REFUSALS = {UsageRefused: DEFAULT_STYLE, OutsideProject: DEFAULT_STYLE, Conflict: DEFAULT_STYLE}

_WITHHELD = "not determinable -- an unchecked unit below may record it, so this run does not guess"


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, hung off the subparser chitragupta/cli/review/ created."""
    if parser is None:
        parser = ClickParser(
            description="Report whether an assembled book carries every citekey its units do.",
        )
    parser.add_argument("draft", help="Path to the assembled document (e.g. book.tex)")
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
        lambda draft: build_union(
            draft, formats=_emit.formats(args), record_json=args.json, write=args.write
        ),
        render_report,
        as_json=args.json,
        what=ASSEMBLED,
        refusals=REFUSALS,
    )


def render_text(payload: UnionPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def _found(report: UnionReport, status: str) -> list:
    return [finding for finding in report["findings"] if finding["status"] == status]


def _lost_lines(report: UnionReport) -> list[str]:
    dropped = _found(report, "dropped")
    if not dropped:
        return ["Lost in assembly: none."]
    return ["Lost in assembly (a unit stands on it, the book carries it nowhere):"] + [
        f"  - {f['citekey']}: stood on by {', '.join(f['units'])}" for f in dropped
    ]


def _appeared_lines(report: UnionReport) -> list[str]:
    if not report["appeared_determinable"]:
        return [f"Cited outside any unit: {_WITHHELD}."]
    appeared = _found(report, "appeared")
    if not appeared:
        return ["Cited outside any unit: none."]
    return ["Cited outside any unit:"] + [f"  - {f['citekey']}" for f in appeared]


def render_report(report: UnionReport) -> str:
    checked, unchecked = report["units_checked"], report["units_unchecked"]
    included = [entry for entry in checked if entry["included"]]
    lines = [
        f"Citekey union for {report['draft']}",
        f"Accepted units included: {len(included)} of {len(checked)}"
        + (f" ({len(unchecked)} not checked)" if unchecked else ""),
        f"Citekeys stated outside any unit: {report['citekeys_outside_units']}",
    ]
    if report["includes_outside_units"]:
        lines.append(f"  - read outside the units: {', '.join(report['includes_outside_units'])}")
    if report["includes_unresolved"]:
        lines.append(f"  - named but not read: {', '.join(report['includes_unresolved'])}")
    lines += _lost_lines(report) + _appeared_lines(report)
    if unchecked:
        lines.append("Not checked:")
        lines += [
            f"  - {entry['unit']} -- {entry['state']}"
            + ("" if entry["included"] else "; also not included in the assembly")
            for entry in unchecked
        ]
    return "\n".join(lines) + "\n"
