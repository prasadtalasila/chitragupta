"""The house vocabulary's rules: a figure that loads the house block and then writes past it.

Colour rules read the colour pgf used, not the expression. A path fill outside a node is not logged,
so it is not seen. These need no shared frame, so they run where the connector rules cannot; a
line's name there is a best guess.
"""

import re

from chitragupta.core._tex_comments import strip_comments
from chitragupta.core.figure._block import _END_RE, _START_RE
from chitragupta.core.figure._colour import RGB, WHITE, hex_code, mix
from chitragupta.core.figure._connector_check import NO_DRAWN
from chitragupta.core.figure._connectors import MM, connectors, shown_as
from chitragupta.core.figure._contrast import colour_names
from chitragupta.core.figure._focal import cgkey_nodes, declaration, styled_nodes
from chitragupta.core.figure._labels import drawing, nodes
from chitragupta.core.figure._overlap import is_badge
from chitragupta.core.figure._rules import FIGURE, Finding
from chitragupta.core.review.figure_layout import Drawn, DrawnNode, FigureResult
from chitragupta.core.review.figure_layout._check_one import _expand_loops as expand_loops
from chitragupta.core.review.figure_layout._paint import Paint
from chitragupta.core.review.figure_layout._scan import blank_groups, path_spans

HOUSE = ("type-below-floor", "colour-off-palette", "tint-outside-band")
NO_BLOCK = "the figure carries no house block to read its palette from"
CANVAS = "a transform canvas scales text where the probe cannot read it"
_CANVAS_RE = re.compile(r"\btransform canvas\b")
NESTED = "a picture inside a node label scales text where the probe cannot read it"
_NESTED_RE = re.compile(r"\\tikz(?![a-zA-Z@])|\\begin\s*\{tikzpicture\}")

# The probe document's body size; TeX's 11.96pt still counts as body.
FLOOR_PT = 12.0
_ROUNDING_PT = 0.05
# docs/TIKZ-STYLE.md's tint band.
BAND = (6, 12)
# xcolor keeps five decimals but this mixes from two-digit hex, so they differ by up to a hex step.
_SAME = 1.5 / 255

_PIC_RE = re.compile(r"\\pic\b")
# Followed by its options, name or type, so the `cg pic colour` key is not one.
_PATH_PIC_RE = re.compile(r"(?<![\w\\])pic\b(?=\s*[\[({])")
_POINT_RE = re.compile(r"\(([^()]*)\)")
_AT_RE = re.compile(r"\bat\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)")
_WELL_RE = re.compile(r"(?<![\w-])cgwell(?![\w-])")
# A hue is a palette name the block gives a `Text` shade.
_HUE_RE = re.compile(r"\\colorlet\{(\w+)Text\}")


def house_check(source: str, figure: FigureResult) -> tuple[list[Finding], list[tuple[str, str]]]:
    """Not measured: all without drawn nodes, the colour rules without a house block, the type
    floor where a scale is hidden from the probe.
    """
    if figure.drawn is None:
        return [], [(rule, NO_DRAWN) for rule in HOUSE]
    why = _scale_hidden(source)
    found, unmeasured = ([], [(HOUSE[0], why)]) if why else (type_floor(figure.drawn), [])
    if _block(source) is None:
        return found, unmeasured + [(rule, NO_BLOCK) for rule in HOUSE[1:]]
    return found + paint_rules(source, figure.drawn), unmeasured


def _scale_hidden(source: str) -> str:
    """`""` where the probe sees every scale the text prints at."""
    if _CANVAS_RE.search(strip_comments(source)):
        return CANVAS
    if any(_NESTED_RE.search(node.label) for node in nodes(drawing(source))):
        return NESTED
    return ""


def source_rules(source: str, drawn: Drawn | None = None) -> list[Finding]:
    """These hold whether or not the figure compiled; `drawn` turns a loop's accent into the nodes
    it drew.
    """
    keyed = cgkey_nodes(source)
    if drawn is not None:
        keyed = expand_loops(keyed, {}, drawn)
    found = []
    if len(keyed) > 1:
        found.append(
            Finding("focal-count", FIGURE, f"{len(keyed)} accented nodes: {', '.join(keyed)}")
        )
    return found + unnamed_pics(source)


def type_floor(drawn: Drawn) -> list[Finding]:
    limit = FLOOR_PT - _ROUNDING_PT
    found = []
    for name, node in _each_node(drawn):
        sizes = [run.size_pt for run in node.runs]
        low = [run.size_pt for run in node.runs if not run.math and run.size_pt < limit]
        if not low and sizes and max(sizes) < limit:
            low = sizes
        if low:
            measured = f"{min(low):.1f}pt, floor {FLOOR_PT:g}pt"
            found.append(Finding("type-below-floor", shown_as(name, node), measured))
    return list(dict.fromkeys(found))


def _each_node(drawn: Drawn) -> list[tuple[str, DrawnNode]]:
    """Each picture's own, so a name a later one reuses is still read."""
    return [item for panel in drawn.panels or [drawn] for item in panel.nodes.items()]


class _Palette:
    """Each colour stands for every white tint of it."""

    def __init__(self, block: str) -> None:
        self.hues = set(_HUE_RE.findall(block))
        self.colours = [
            (tuple(int(code[i : i + 2], 16) / 255 for i in (1, 3, 5)), name)
            for code, name in colour_names(block).items()
        ]

    def find(self, colour: RGB) -> tuple[str, int] | None:
        """Nearest, because a grey tint of `cgMute` is also near some tint of `cgInk`."""
        near = []
        for rgb, name in self.colours:
            share = _share(rgb, colour)
            tint = mix(rgb, WHITE, share / 100)
            error = max(abs(a - b) for a, b in zip(tint, colour))
            if error <= _SAME:
                near.append((error, name, share))
        if not near:
            return None
        _, name, share = min(near, key=lambda candidate: candidate[0])
        return name, share

    def has(self, colour: RGB) -> bool:
        return self.find(colour) is not None

    def hue(self, colour: RGB) -> tuple[str, int] | None:
        """`None` for anything but a hue or a shade of one (white, paper, ink)."""
        name, share = self.find(colour) or ("", 0)
        if name in self.hues or name.removesuffix("Line").removesuffix("Text") in self.hues:
            return name, share
        return None


def _share(base: RGB, colour: RGB) -> int:
    """Read on the channel `base` sits farthest from white on."""
    reach, channel = max((1 - value, i) for i, value in enumerate(base))
    if reach == 0:
        return 100
    return max(1, min(100, round(100 * (1 - colour[channel]) / reach)))


def paint_rules(source: str, drawn: Drawn) -> list[Finding]:
    """Each colour once per target."""
    palette = _Palette(_block(source) or "")
    found = []
    for name, node in _each_node(drawn):
        target = shown_as(name, node)
        found += _node_paint(target, node, palette)
        if node.fill is not None and node.runs and not is_badge(node):
            found += _tint(target, node.fill, palette)
    found += _line_paint(drawn, palette)
    return list(dict.fromkeys(found))


def _node_paint(target: str, node: DrawnNode, palette: _Palette) -> list[Finding]:
    painted = [("border", node.stroke), ("fill", node.fill)]
    found = [
        Finding("colour-off-palette", target, f"{what} {_written(paint)}")
        for what, paint in painted
        if paint is not None and not palette.has(paint.colour)
    ]
    found += [
        Finding("colour-off-palette", target, f"text {hex_code(run.colour)}")
        for run in node.runs
        if not palette.has(run.colour)
    ]
    return found


def _line_paint(drawn: Drawn, palette: _Palette) -> list[Finding]:
    """A connector is named by its ends, any other line by its start in mm."""
    named = {
        id(con.line): con.name for panel in drawn.panels or [drawn] for con in connectors(panel)[0]
    }
    found = []
    for line in drawn.lines:
        if line.stroke is None or palette.has(line.stroke.colour):
            continue
        x, y = line.points[0]
        target = named.get(id(line)) or f"({x / MM:.1f},{y / MM:.1f})"
        found.append(Finding("colour-off-palette", target, f"line {_written(line.stroke)}"))
    return found


def _tint(target: str, fill: Paint, palette: _Palette) -> list[Finding]:
    hue = palette.hue(fill.colour)
    if hue is None:
        return []
    name, share = hue
    is_hue = name in palette.hues
    if is_hue and BAND[0] <= share <= BAND[1]:
        return []
    if share < 100 and not is_hue:
        return []
    shown = fill.written if _readable(fill) else (name if share == 100 else f"{name}!{share}")
    return [Finding("tint-outside-band", target, f"{shown}, band {BAND[0]} to {BAND[1]}")]


def unnamed_pics(source: str) -> list[Finding]:
    text = strip_comments(source)
    wells = set(styled_nodes(text, _WELL_RE))
    found = []
    for start, where in _pics(text):
        if where.split(".")[0] in wells:
            continue
        end = declaration(text, start)[2]
        close = text.find("}", end)
        kind = text[end + 1 : close].strip() if text.startswith("{", end) else "pic"
        found.append(Finding("unnamed-pic", f"{kind} at ({where})", "not in a named cgwell"))
    return found


def _pics(text: str) -> list[tuple[int, str]]:
    """`(offset past the keyword, position)` in source order. A path's `pic` operation sits at the
    point before it.
    """
    found = []
    for match in _PIC_RE.finditer(text):
        end = declaration(text, match.end())[2]
        at = _AT_RE.search(text, match.end(), end)
        found.append((match.end(), at.group(1).strip() if at else "0,0"))
    for start, end in path_spans(text):
        for match in _PATH_PIC_RE.finditer(text, start, end):
            points = _POINT_RE.findall(blank_groups(text[start : match.start()]))
            found.append((match.end(), points[-1].strip() if points else "0,0"))
    return sorted(found)


def _written(paint: Paint) -> str:
    if not paint.written:
        return "(current colour)"
    return paint.written if _readable(paint) else hex_code(paint.colour)


def _readable(paint: Paint) -> bool:
    return bool(paint.written) and "\\" not in paint.written


def _block(source: str) -> str | None:
    start, end = _START_RE.search(source), _END_RE.search(source)
    if start is None or end is None or end.start() < start.start():
        return None
    return source[start.start() : end.end()]
