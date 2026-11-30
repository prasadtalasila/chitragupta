"""`review figure`: what a draft's TikZ figures' own geometry says."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.review.figure_layout import (
    NOT_YET_PRINTED,
    FigurePayload,
    FigureShown,
    build_figure,
    figure_lines,
)

BUILD = build_figure  # pylint: disable=invalid-name


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, hung off the subparser chitragupta/cli/review/ created."""
    if parser is None:
        parser = ClickParser(
            description="Report what a draft's TikZ figures' own geometry says.",
        )
    parser.add_argument("draft", help="Path to the draft whose figures to check")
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
    """Exits 0 whatever it finds; 1 for a draft the layer will not read."""
    return _emit.run(
        args.draft,
        lambda draft: build_figure(
            draft, formats=_emit.formats(args), record_json=args.json, write=args.write
        ),
        render_report,
        as_json=args.json,
        not_yet_printed=NOT_YET_PRINTED,
    )


def render_text(payload: FigurePayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(report: FigureShown) -> str:
    if not report["figures"]:
        return f"No figures found in {report['draft']} -- nothing to check.\n"
    lines = [f"TikZ layout check for {report['draft']}", ""]
    for index, figure in enumerate(report["figures"]):
        # A figure with nothing to say gets no empty heading.
        said = figure_lines(report, index)
        if said:
            lines += [f"{figure['path']}:", *said]
    if not report["findings"]:
        lines += ["", "No layout findings. This is not a verdict on the figure."]
    return "\n".join(lines) + "\n"
