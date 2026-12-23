"""Connectors: the drawn lines whose ends touch two different nodes. Other strokes are returned too,
so the report counts what went unchecked. Coordinates are pt.
"""

import math
from dataclasses import dataclass

from chitragupta.core.review.figure_layout import (
    Box,
    Drawn,
    DrawnLine,
    DrawnNode,
    Point,
    contains,
)

MM = 72.27 / 25.4

# TikZ ends lines on the border to rounding, and a border anchor sits out by half the line width.
ATTACH_PT = 1.5

# A box below this in either dimension is a point or a hairline.
_DEGENERATE_PT = 0.5

# The probe's name for TikZ's unnamed nodes: labels and stray text, never connected.
LABEL_PREFIX = "cgu-"


@dataclass(frozen=True)
class Connector:
    line: DrawnLine
    start: str
    end: str
    name: str


def solid(drawn: Drawn) -> dict[str, DrawnNode]:
    return {
        name: node
        for name, node in drawn.nodes.items()
        if not name.startswith(LABEL_PREFIX)
        and node.shape != "coordinate"
        and node.box[2] - node.box[0] > _DEGENERATE_PT
        and node.box[3] - node.box[1] > _DEGENERATE_PT
    }


def attach(point: Point, nodes: dict[str, DrawnNode]) -> str | None:
    """The smallest box within `ATTACH_PT`, so an end inside a zone card attaches to the member, not
    the card.
    """
    hits = [node for node in nodes.values() if _within(point, node.box, ATTACH_PT)]
    if not hits:
        return None
    return min(hits, key=lambda node: _area(node.box)).name


def connectors(drawn: Drawn) -> tuple[list[Connector], list[DrawnLine]]:
    """In drawing order."""
    nodes = solid(drawn)
    found, loose = [], []
    for line in drawn.lines:
        start, end = attach(line.points[0], nodes), attach(line.points[-1], nodes)
        if start and end and start != end:
            name = f"{shown_as(start, nodes[start])}->{shown_as(end, nodes[end])}"
            found.append(Connector(line, start, end, name))
        else:
            loose.append(line)
    return found, loose


def shown_as(name: str, node: DrawnNode) -> str:
    """Its own name, or its centre for an unnamed or TikZ-named (`tikz@f@<n>`) node."""
    if not name.startswith(LABEL_PREFIX) and "@" not in name:
        return name
    x = (node.box[0] + node.box[2]) / 2
    y = (node.box[1] + node.box[3]) / 2
    return f"({x / MM:.1f},{y / MM:.1f})"


def zones(nodes: dict[str, DrawnNode]) -> set[str]:
    """The nodes that contain another; a `coordinate` never counts as a member."""
    return {
        name
        for name, node in nodes.items()
        if any(
            other is not node
            and other.shape != "coordinate"
            and _area(other.box) < _area(node.box)
            and contains(node.box, other.box)
            for other in nodes.values()
        )
    }


def segments(points: tuple[Point, ...]) -> list[tuple[Point, Point]]:
    return list(zip(points, points[1:]))


def shrink(box: Box, by: float) -> Box:
    return (box[0] + by, box[1] + by, box[2] - by, box[3] - by)


def segment_box_gap(p: Point, q: Point, box: Box) -> float:
    if _clips(p, q, box):
        return 0.0
    corners = [(box[0], box[1]), (box[0], box[3]), (box[2], box[1]), (box[2], box[3])]
    return min([point_box(p, box), point_box(q, box)] + [point_segment(c, p, q) for c in corners])


def point_segment(c: Point, p: Point, q: Point) -> float:
    dx, dy = q[0] - p[0], q[1] - p[1]
    length = dx * dx + dy * dy
    t = (
        0.0
        if length == 0
        else max(0.0, min(1.0, ((c[0] - p[0]) * dx + (c[1] - p[1]) * dy) / length))
    )
    return math.hypot(c[0] - (p[0] + t * dx), c[1] - (p[1] + t * dy))


def _clips(p: Point, q: Point, box: Box) -> bool:
    """Liang-Barsky."""
    low, high = 0.0, 1.0
    dx, dy = q[0] - p[0], q[1] - p[1]
    for step, gap in (
        (-dx, p[0] - box[0]),
        (dx, box[2] - p[0]),
        (-dy, p[1] - box[1]),
        (dy, box[3] - p[1]),
    ):
        if step == 0:
            if gap < 0:
                return False
            continue
        t = gap / step
        if step < 0:
            low = max(low, t)
        else:
            high = min(high, t)
        if low > high:
            return False
    return True


def point_box(point: Point, box: Box) -> float:
    dx = max(box[0] - point[0], 0.0, point[0] - box[2])
    dy = max(box[1] - point[1], 0.0, point[1] - box[3])
    return math.hypot(dx, dy)


def _within(point: Point, box: Box, tolerance: float) -> bool:
    return point_box(point, box) <= tolerance


def _area(box: Box) -> float:
    return (box[2] - box[0]) * (box[3] - box[1])
