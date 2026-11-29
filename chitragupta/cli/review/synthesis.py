"""`review synthesis`: how many sources each unit of a draft rests on."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.review import _units
from chitragupta.core.review.synthesis import SynthesisPayload, SynthesisReport, build_synthesis

BUILD = build_synthesis  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, declared once for chitragupta/cli/review/__init__.py."""
    if parser is None:
        parser = ClickParser(
            description="Report how many sources each unit of a draft rests on.",
        )
    parser.add_argument("draft", help="Path to the draft to check")
    parser.add_argument(
        "--unit",
        choices=_units.KINDS,
        help="Measure at this unit instead of the one this draft's "
        "genre binds at. The genre is read from the dossier's "
        "scope.md; this is for a draft that has none.",
    )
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
        lambda draft: build_synthesis(
            draft,
            unit=args.unit,
            formats=_emit.formats(args),
            record_json=args.json,
            write=args.write,
        ),
        render_report,
        as_json=args.json,
    )


def render_text(payload: SynthesisPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(report: SynthesisReport) -> str:
    kind = report["unit"]
    lines = [
        f"Multi-source synthesis for {report['draft']}",
        f"Unit: {kind} (from {report['unit_source']})",
    ]
    if report["single_source_pct"] is None:
        lines.append(f"This draft cites nothing: {report['units_total']} {kind}s.")
        return "\n".join(lines) + "\n"
    citing = report["units_total"] - report["uncited"]
    lines.append(
        f"{report['single_source']}/{citing} citing {kind}s rest on "
        f"one source ({report['single_source_pct']:.0f}%); "
        f"{report['declared']} of those are declared."
    )
    for entry in report["findings"]:
        keys = ", ".join(entry["citekeys"])
        note = " [declared]" if entry["declared"] else ""
        lines.append(f"  - line {entry['line']}: {entry['kind']} -- {keys}{note}")
    return "\n".join(lines) + "\n"
