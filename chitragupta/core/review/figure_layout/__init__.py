"""TikZ layout check: what a figure's own geometry says about it. Never a gate, no write lock, exit
0 whatever it finds. What was measurable is reported, never inferred (#405).

This package measures; it never places. TikZ owns the layout, and nothing in `_geometry.py` returns
a position: computing one would make this a second layout engine that silently disagrees with TikZ.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import TypedDict

from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.draft.render_output._errors import MissingBinary, _require
from chitragupta.core.draft.render_output._figures import (
    _figure_refs,
    _require_tikz,
    _resolve_sibling,
)
from chitragupta.core.review.figure_layout._geometry import (
    BBOX_NAME,
    Box,
    edge_gap,
    emptiness,
    has_extent,
    leaves,
    contains,
    intersects,
    overlaps,
    protrudes,
)
from chitragupta.core.review.figure_layout._check_one import check_figure
from chitragupta.core.review.figure_layout._drawn import Drawn, DrawnLine, DrawnNode, Point
from chitragupta.core.review.figure_layout._result import FigureResult
from chitragupta.core.review.figure_layout._report import (
    EMPTINESS_LABEL,
    FigureFinding,
    extras,
    figure_lines,
    payload,
    render_markdown,
)
from chitragupta.core.review.figure_layout._probe import (
    FigureCompileError,
    Measurement,
    measure,
    node_boxes,
    node_names,
    parse_boxes,
    parse_input_width,
    parse_panels,
    scaffold,
)
from chitragupta.core.review.figure_layout._source import (
    MAX_NODE_WORDS,
    ambiguous_edges,
    edge_list,
    loads_library_by_hand,
    overlong_nodes,
    stranded_arrowheads,
)

__all__ = [
    "BBOX_NAME",
    "Box",
    "Drawn",
    "DrawnLine",
    "DrawnNode",
    "EMPTINESS_LABEL",
    "FigureCompileError",
    "FigureResult",
    "MAX_NODE_WORDS",
    "ambiguous_edges",
    "Measurement",
    "MissingBinary",
    "Point",
    "check_draft",
    "check_figure",
    "edge_gap",
    "contains",
    "edge_list",
    "emptiness",
    "extras",
    "figure_lines",
    "figures_in",
    "has_extent",
    "leaves",
    "intersects",
    "loads_library_by_hand",
    "measure",
    "node_boxes",
    "node_names",
    "overlaps",
    "overlong_nodes",
    "parse_boxes",
    "parse_input_width",
    "parse_panels",
    "payload",
    "protrudes",
    "render_markdown",
    "scaffold",
    "stranded_arrowheads",
]


def figures_in(draft_path: Path) -> list[Path]:
    """A dangling reference is dropped: `render_output` already warns about it."""
    text = draft_path.read_text(encoding="utf-8")
    resolved = (_resolve_sibling(draft_path.parent, ref) for ref in _figure_refs(text))
    return [path for path in resolved if path is not None]


def check_draft(draft_path: Path) -> list[FigureResult]:
    """Both `lualatex` and `tikz.sty` are probed, once: `_require_tikz()` says nothing without
    `kpsewhich`, so on a host with no TeX at all it alone would crash later. A figure that does not
    compile is a finding on that figure only.
    """
    figures = figures_in(draft_path)
    if not figures:
        return []

    skipped = ""
    try:
        _require("lualatex")
        _require_tikz()  # pragma: no cover-windows
    except MissingBinary as exc:
        skipped = str(exc)

    return [check_figure(path, skipped) for path in figures]


class FigureEntry(TypedDict):
    path: str
    edges: list[list[str]]
    empty_fraction: float | None
    empty_fraction_note: str
    geometry_checked: bool
    names_declared: list[str]
    names_unmeasured: list[str]


class FigureReport(review.AidEnvelope):
    findings: list[FigureFinding]
    figures: list[FigureEntry]


class FigureShown(FigureReport):
    geometry_skipped: str
    finding_figure: list[int]


class FigurePayload(FigureShown, results.Noted):
    written: dict[str, str]


# Kept off stdout and the filed `.json`; the text reads them.
NOT_YET_PRINTED = ("geometry_skipped", "finding_figure")


INVOCATION = Invocation(
    "review figure",
    Positional("draft", kind="path"),
    Flag("write", "--write"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
)


@results.command(INVOCATION)
def build_figure(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    write: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> FigurePayload:
    draft_path = review.reviewable(draft)
    checked = check_draft(draft_path)
    report = review.placed(envelope, payload(draft_path, checked, envelope["command"]))
    shown = FigureShown(**report, **extras(checked))
    review.show(shown)
    written = (
        review.file_report(draft_path, "figure", report, render_markdown(shown), formats, notes)
        if write
        else {}
    )
    return FigurePayload(**shown, written=written)
