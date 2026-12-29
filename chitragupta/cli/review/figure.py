"""`review figure`: what a draft's TikZ figures' own geometry says."""

import argparse
from functools import partial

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
    return _emit.report_parser(
        parser,
        "Report what a draft's TikZ figures' own geometry says.",
        draft="Path to the draft whose figures to check",
        printed="findings",
    )


def main(argv: list[str]) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    return _emit.run(
        args.draft,
        partial(build_figure, formats=_emit.formats(args), write=args.write),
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
        said = figure_lines(report, index)
        if said:
            lines += [f"{figure['path']}:", *said]
    if not report["findings"]:
        lines += ["", "No layout findings. This is not a verdict on the figure."]
    return "\n".join(lines) + "\n"
