"""TikZ layout check: what a figure's own geometry says about it.

The mechanical half of docs/TIKZ-STYLE.md (#314, D2). A review aid,
never a gate, no write lock, exit 0 whatever it finds. Node overlap,
protrusion and "nothing measurable" need lualatex; text overload, the
edge list, stranded arrowheads and hand-loaded libraries (#781) do not.
What was measurable is reported, never inferred (#405). Corner emptiness
is continuous and consumed by nothing (R3). Arrow crossings are not
checked: a bad approximation would be worse than none.

**This package measures; it never places.** TikZ owns the layout; every
coordinate enters through `_probe.py`'s injected `\\pgfpointanchor`, and
nothing in `_geometry.py` returns a position. Computing one would make
this a second, worse layout engine that silently disagrees with TikZ.

The edge list is the cheapest faithfulness check: diagram failures are
mostly wrong or missing edges, invisible to any pixel check.

Usage:
    python -m chitragupta.review figure <draft.md>
    python -m chitragupta.review figure <draft.md> --json
    python -m chitragupta.review figure <draft.md> --write
"""

# The thresholds in `_geometry.py` are this module's calibration for an
# advisory report, generous so ordinary layouts pass: a finding to agree
# or disagree with, not a number to drive down.

import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import TypedDict

from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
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

# Re-exported as one import; `_source` compiles nothing, `_geometry` is
# arithmetic, and only `_probe` shells out to lualatex.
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
    "payload",
    "protrudes",
    "render_markdown",
    "scaffold",
    "stranded_arrowheads",
]


def figures_in(draft_path: Path) -> list[Path]:
    """Every TikZ figure file `draft_path` references, as real paths.

    Reuses `core/draft/render_output/_figures.py`'s marker parsing and sibling-only
    resolution rather than a second parser. A dangling reference is
    dropped: `render_output` already warns about it.
    """
    text = draft_path.read_text(encoding="utf-8")
    resolved = (_resolve_sibling(draft_path.parent, ref) for ref in _figure_refs(text))
    return [path for path in resolved if path is not None]


def check_draft(draft_path: Path) -> list[FigureResult]:
    """Every figure in `draft_path`, checked as far as this host allows.

    The toolchain is probed once. Both `lualatex` and `tikz.sty` are
    required: `_require_tikz()` says nothing without `kpsewhich`, so on a
    host with no TeX at all (CI's Windows leg) it alone would crash later.
    A figure that does not compile is a finding on that figure only.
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
    findings: list[dict]
    figures: list[FigureEntry]


class FigureShown(FigureReport):
    geometry_skipped: str
    finding_figure: list[int]


class FigurePayload(FigureShown, results.Noted):
    written: dict[str, str]


# Kept off stdout and the filed `.json`: the text reads them, and the
# document never carried them (#1280's J left them out).
NOT_YET_PRINTED = ("geometry_skipped", "finding_figure")


def _command(draft_path: Path, as_json: bool, write: bool) -> str:
    """The invocation recorded in the Markdown header and JSON envelope."""
    parts = ["python", "-m", "chitragupta.review", "figure", str(draft_path)]
    if as_json:
        parts += ["--json"]
    if write:
        parts += ["--write"]
    return shlex.join(parts)


# `record_json` and `write` are recorded in `command` until #1275 makes it canonical.
@results.command(
    "review figure", lambda a: _command(Path(a["draft"]), a["record_json"], a["write"])
)
def build_figure(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    record_json: bool = False,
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
