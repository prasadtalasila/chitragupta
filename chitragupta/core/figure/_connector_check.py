"""The connector rules, `c1` to `c7`, as `figure check` runs them (#1054)."""

from chitragupta.core._tex_comments import strip_comments
from chitragupta.core.figure._clearance_rules import tag_clearance, tag_covered, transit
from chitragupta.core.figure._connectors import connectors, solid
from chitragupta.core.figure._route_rules import attach_points, coincident, dangling, orthogonal
from chitragupta.core.figure._rules import RULES, Finding
from chitragupta.core.review.figure_layout import Drawn, FigureResult

CONNECTOR = tuple(rule for rule in RULES if rule.startswith("c") and rule[1].isdigit())

# Lines and node boxes must share a frame, and `transform canvas` or pictures the probe did not
# split break that.
NO_DRAWN = "the probe reported no drawn lines"
CANVAS = "the figure uses `transform canvas`, which moves lines out of the nodes' frame"
SEVERAL = "{} tikzpictures; their nodes are not in one frame"


def connector_rules(
    source: str, figure: FigureResult, layout: str, pictures: int
) -> tuple[list[Finding], list[tuple[str, str]]]:
    """`pictures` is the file's `tikzpicture` count; several are measured each in its own frame."""
    why = unconnectable(source, figure, pictures)
    if why:
        return [], [(rule, why) for rule in CONNECTOR]
    found, round_nodes = [], []
    for drawn in panels(figure.drawn):
        cons, _ = connectors(drawn)
        attached, rounds = attach_points(cons, solid(drawn), layout)
        round_nodes += rounds
        found += (
            orthogonal(cons, layout)
            + tag_clearance(cons, drawn)
            + coincident(cons)
            + attached
            + transit(cons, drawn, layout)
            + tag_covered(cons, drawn)
            + dangling(drawn)
        )
    if not round_nodes:
        return found, []
    return found, [("c4-attach", f"round nodes, which have no sides: {', '.join(round_nodes)}")]


def panels(drawn: Drawn) -> list[Drawn]:
    return drawn.panels or [drawn]


def unconnectable(source: str, figure: FigureResult, pictures: int) -> str:
    """`""` when they can. k1 and k2 read the same lines and boxes, so share it. Several pictures
    can only where the probe split them.
    """
    if figure.drawn is None:
        return NO_DRAWN
    if pictures > 1 and not figure.drawn.panels:
        return SEVERAL.format(pictures)
    if "transform canvas" in strip_comments(source):
        return CANVAS
    return ""
