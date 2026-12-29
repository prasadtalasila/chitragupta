"""Reading and measuring one TikZ picture, for `core/figure` and `core/review` alike, so it
imports neither.

This package measures; it never places. TikZ owns the layout, and nothing in `_geometry.py` returns
a position: computing one would make this a second layout engine that silently disagrees with TikZ.
"""

from chitragupta.core.tikz._check_one import check_figure
from chitragupta.core.tikz._drawn import Drawn, DrawnLine, DrawnNode, Point
from chitragupta.core.tikz._geometry import (
    BBOX_NAME,
    Box,
    area,
    contains,
    edge_gap,
    emptiness,
    has_extent,
    intersects,
    leaves,
    overlaps,
    protrudes,
)
from chitragupta.core.tikz._probe import (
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
from chitragupta.core.tikz._result import EMPTINESS_LABEL, FigureResult
from chitragupta.core.tikz._source import (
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
    "Measurement",
    "Point",
    "ambiguous_edges",
    "area",
    "check_figure",
    "contains",
    "edge_gap",
    "edge_list",
    "emptiness",
    "has_extent",
    "intersects",
    "leaves",
    "loads_library_by_hand",
    "measure",
    "node_boxes",
    "node_names",
    "overlaps",
    "overlong_nodes",
    "parse_boxes",
    "parse_input_width",
    "parse_panels",
    "protrudes",
    "scaffold",
    "stranded_arrowheads",
]
