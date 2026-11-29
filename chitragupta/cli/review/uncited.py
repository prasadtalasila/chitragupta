"""`review uncited`: which sentences of a draft carry no citation at all."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.review import _units
from chitragupta.core.review.uncited_prose import (
    ORDINARY,
    UncitedPayload,
    UncitedReport,
    build_uncited,
)

BUILD = build_uncited  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, declared once for chitragupta/cli/review/__init__.py."""
    if parser is None:
        parser = ClickParser(
            description="Report which sentences of a draft carry no citation.",
        )
    parser.add_argument("draft", help="Path to the draft to check")
    parser.add_argument(
        "--genre",
        choices=sorted(_units.UNCITED_PROSE),
        help="Read the draft under this genre instead of the one "
        "its dossier records. The genre decides whether "
        "uncited prose raises findings at all; this is for a "
        "draft with no dossier, or to read one strictly on "
        "purpose.",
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


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _emit.run(
        args.draft,
        lambda draft: build_uncited(
            draft,
            genre=args.genre,
            formats=_emit.formats(args),
            record_json=args.json,
            write=args.write,
        ),
        render_report,
        as_json=args.json,
    )


def render_text(payload: UncitedPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(report: UncitedReport) -> str:
    lines = [
        f"Uncited prose in {report['draft']}",
        f"Genre: {report['genre'] or 'not recorded'} "
        f"({report['genre_source']}) -- uncited prose is {report['standing']}",
        f"{report['uncited']}/{report['sentences_total']} claim-bearing sentences "
        f"carry no citation, {report['bare']} in a block citing nothing",
    ]
    if report["standing"] == ORDINARY:
        lines.append("No findings raised: this genre's prose is original by design.")
        return "\n".join(lines) + "\n"
    for finding in report["findings"]:
        mark = " " if finding["block_cites"] else "*"
        lines.append(f"  {mark} line {finding['line']}: {finding['sentence']}")
    return "\n".join(lines) + "\n"
