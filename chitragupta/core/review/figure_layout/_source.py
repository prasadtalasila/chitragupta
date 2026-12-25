"""The checks that read a figure's source and never compile it, so they run where TeX Live is not
installed.
"""

import re

from chitragupta.core._tex_comments import strip_comments
from chitragupta.core.review.figure_layout._scan import (
    NESTING,
    blank_groups,
    declaration,
    path_bodies,
    path_spans,
)
from chitragupta.core.review.figure_layout._tips import house_styles, style_definitions, tips

# docs/TIKZ-STYLE.md's conciseness rule; the report quotes it back.
MAX_NODE_WORDS = 15

__all__ = [
    "MAX_NODE_WORDS",
    "edge_list",
    "loads_library_by_hand",
    "named_nodes",
    "node_keywords",
    "overlong_nodes",
    "stranded_arrowheads",
    "strip_comments",
]

# The lookbehind keeps `node` inside a label (`{a node (of sorts)}`) from declaring a node, which
# would make the probe fail to compile the figure.
_NODE_KEYWORD = r"(?:\\node|(?<=[{;\]>|)\-])\s*node)"

_NODE_START_RE = re.compile(_NODE_KEYWORD)
# Inside a path, `node` may follow any operator (`\path node`, `edge node`), which the lookbehind
# above leaves out.
_PATH_NODE_RE = re.compile(r"(?<!\\)\bnode\b(?=\s*(?:[\[({]|at\b))")


def node_keywords(text: str) -> list[int]:
    """The offset past each `node` keyword, in source order. One inside an earlier node's label is
    prose, and would make the probe fail to compile the figure.
    """
    starts = {match.end() for match in _NODE_START_RE.finditer(text)}
    starts |= {m.end() for s, e in path_spans(text) for m in _PATH_NODE_RE.finditer(text, s, e)}
    found, covered = [], 0
    for end in sorted(starts):
        if end < covered:
            continue
        declared = declaration(text, end)
        if declared is not None:
            covered = declared[2]
        found.append(end)
    return found


def _declared(source: str) -> list[tuple[str, str]]:
    """`(name, label)` in source order, comments stripped; the name is `""` for an unnamed node."""
    text = strip_comments(source)
    found = []
    for end in node_keywords(text):
        declared = declaration(text, end)
        if declared is not None:
            found.append((declared[0], declared[1]))
    return found


def named_nodes(source: str) -> list[tuple[str, str]]:
    """In source order, comments stripped."""
    return [(name, label) for name, label in _declared(source) if name]


_PAREN_TOKEN_RE = re.compile(r"\(([^)]*)\)")

# An `edge` or a named on-path node makes consecutive tokens not the two ends of one line. `cgedge`
# has no word boundary before `edge`.
_ON_PATH_RE = re.compile(r"\bedge\b|\bnode\b\s*(?:\[[^\]]*\]\s*)?\(")

# A name can never contain a comma, which also catches macro-valued coordinates like `(\x,-0.12)`
# that a numeric test would report as an edge.
_COORDINATE_RE = re.compile(r"^[^)]*,")

# A lone loop variable `(\p)`: node names never start with a backslash, and `\p -> \q` in a report
# breaks its pdf render (#389).
_MACRO_TOKEN_RE = re.compile(r"^\s*\\")

_CONTROL_SEQUENCE_RE = re.compile(r"\\[a-zA-Z]+\s*")


def _label_words(label: str) -> int:
    plain = _CONTROL_SEQUENCE_RE.sub(" ", label).replace("{", " ").replace("}", " ")
    return len(plain.split())


def overlong_nodes(source: str) -> list[tuple[str, int]]:
    """The fix is to cut the text or split the node, never a smaller font (docs/TIKZ-STYLE.md)."""
    return [
        (name or "(unnamed)", count)
        for name, label in _declared(source)
        if "#" not in label and (count := _label_words(label)) > MAX_NODE_WORDS
    ]


def edge_list(source: str) -> list[tuple[str, str]]:
    r"""In source order. Reported for the author to confirm against the prose, never judged: a wrong
    entry is worse than a missing one, since the author trusts it as the wiring.

    Only `\draw`/`\path` are scanned (`\graph`, `\arrow`, `join` are missed); anchors ride along; a
    `\foreach` body is read once, literally, so comma or backslash tokens are dropped.
    """
    edges = []
    for body in path_bodies(strip_comments(source)):
        edges += _pairs(body)
    return edges


def ambiguous_edges(source: str) -> list[tuple[str, str]]:
    """The `edge_list` pairs whose path has an `edge` operator or a named on-path node, so
    consecutive tokens are not ends of one line. `figure check`'s `size-squash` lists these rather
    than measure them.
    """
    return [
        pair
        for body in path_bodies(strip_comments(source))
        if _ON_PATH_RE.search(body)
        for pair in _pairs(body)
    ]


def _pairs(body: str) -> list[tuple[str, str]]:
    names = [
        token.strip()
        for token in _PAREN_TOKEN_RE.findall(body)
        if token.strip() and not _COORDINATE_RE.match(token) and not _MACRO_TOKEN_RE.match(token)
    ]
    return list(zip(names, names[1:]))


# Only the leading option group: a whole-statement scan would find `->` inside a mid-path label.
# `edge[->]` is therefore missed: short, not wrong.
def _split_options(statement: str) -> tuple[str, str]:
    """Split so `shift={(1,0)}` is not read as the first point; options nest so `arrows={->}`
    reaches the tip reader whole. A group left open takes the whole statement.
    """
    text = statement.lstrip()
    if not text.startswith("["):
        return "", blank_groups(statement)
    depth = 0
    for i, char in enumerate(text):
        depth += NESTING.get(char, 0)
        if not depth:
            return text[1:i], blank_groups(text[i + 1 :])
    return text[1:], ""


def _point(token: str) -> str:
    r"""Text, not `float()`, so units and `\foreach` macros still compare."""
    return ",".join(part.strip() for part in token.strip().split(","))


# A `+` or `++` point is relative to one before it, so its text is not where it lands.
_POINT_RE = re.compile(r"(\+?)\+?\s*\(([^)]*)\)")
_COORDINATE_NAME_RE = re.compile(r"\bcoordinate\s*(?:\[[^\]]*\]\s*)?\(\s*([^(),]+?)\s*\)")


def stranded_arrowheads(source: str) -> list[str]:
    """Every bare coordinate where an arrowhead lands mid-stroke (#399). The junction must be a bare
    coordinate: a line through a named node is clipped at its border. Only a second statement
    *starting* at the junction counts, and not one drawing its own head there: two `<->` dimension
    bars sharing an end are fine.
    """
    text = strip_comments(source)
    styles = {**house_styles(), **style_definitions(text)}
    junctions = set(_COORDINATE_NAME_RE.findall(text))
    ends_with_head, opens_at = [], set()
    for start, end in path_spans(text):
        options, body = _split_options(text[start:end])
        points = [
            None if relative else _point(token) for relative, token in _POINT_RE.findall(body)
        ]
        if not points:
            continue
        start_head, end_head = tips(options, styles)
        if not start_head:
            opens_at.add(points[0])
        if end_head:
            ends_with_head.append(points[-1])
    found = []
    for point in ends_with_head:
        bare = point is not None and (_COORDINATE_RE.match(point) or point in junctions)
        if bare and point in opens_at and point not in found:
            found.append(point)
    return found


# TeX internals a figure has no business naming (#781): a workaround for a float-grouping bug the
# renderer fixes, and one that misbehaves once a second figure exists. Matched with or without the
# backslash (`\csname` spelling).
_BY_HAND_RE = re.compile(r"\\?(tikz@library@[A-Za-z.]+@loaded|tikz@node@reset@hook)")


def loads_library_by_hand(source: str) -> list[str]:
    """Comments are stripped: a commented-out workaround is inert."""
    found: list[str] = []
    for name in _BY_HAND_RE.findall(strip_comments(source)):
        if name not in found:
            found.append(name)
    return found
