"""Where a figure's labels are in its source, whether or not it compiles.

A scanner, not a regex: labels and options nest, and a `;` or `node` inside a label must not end or
start anything.
"""

import re
from dataclasses import dataclass

from chitragupta.core._tex_comments import strip_comments
from chitragupta.core.figure._block import _END_RE
from chitragupta.core.review.figure_layout._scan import (
    blank_groups,
    braced,
    declaration,
    path_spans,
)
from chitragupta.core.review.figure_layout._source import _NODE_KEYWORD

_NODE_START_RE = re.compile(_NODE_KEYWORD)
# Inside a path, `node` may follow any operator, which `_source.py`'s lookbehind leaves out.
_PATH_NODE_RE = re.compile(r"(?<!\\)\bnode\b(?=\s*(?:[\[({]|at\b))")
_LOOP_VAR_RE = re.compile(r"(?:\\foreach\s*|/\s*)(\\[a-zA-Z]+)(?=[\s/]|in\b)")


# Not a coordinate, which has a comma, and not a calc `($...$)`.
_END_TOKEN_RE = re.compile(r"\(\s*(?:\[[^\]]*\]\s*)?([A-Za-z][\w-]*)(?:\.[\w ]+)?\s*\)")


def drawing(source: str) -> str:
    """Everything after the house block, whose `node` lines define macros rather than draw."""
    ends = list(_END_RE.finditer(source))
    return strip_comments(source[ends[-1].end() :] if ends else source)


@dataclass(frozen=True)
class Node:
    name: str
    label: str
    on_path: bool
    ends: str  # `a->b` for a node on a path between two names, else ""


def nodes(text: str) -> list[Node]:
    """In source order. A keyword inside an earlier node's label is prose."""
    paths = path_spans(text)
    variables = "|".join(map(re.escape, _LOOP_VAR_RE.findall(text)))
    loop = re.compile(rf"(?:{variables})(?![a-zA-Z])" if variables else r"(?!)")
    keywords = {match.end() for match in _NODE_START_RE.finditer(text)}
    keywords |= {m.end() for s, e in paths for m in _PATH_NODE_RE.finditer(text, s, e)}
    found, covered = [], 0
    for end in sorted(keywords):
        declared = declaration(text, end)
        if end < covered or declared is None:
            continue
        name, label, covered = declared
        # A macro parameter, or a loop variable whose every pass sets a different label: the source
        # text is none of them.
        if "#" in label or loop.search(label):
            continue
        span = next((s for s in paths if s[0] < end < s[1]), None)
        child = text[: end - 4].rstrip().endswith("{")
        on_path = span is not None and not child and text[end - 5 : end] != "\\node"
        found.append(Node(name, label, on_path, _ends(text[span[0] : span[1]]) if on_path else ""))
    return found


def _ends(statement: str) -> str:
    """`first->last`, or `""`; labels and nodes placed on the path are not ends."""
    text = re.sub(r"\bnode\b\s*(?:\[[^\]]*\]\s*)?\([^)]*\)", "node", blank_groups(statement))
    ends = _END_TOKEN_RE.findall(text)
    return f"{ends[0]}->{ends[-1]}" if len(ends) > 1 else ""


def macro_calls(text: str, macro: str, arity: int, name: int, label: int) -> list[tuple[str, str]]:
    found = []
    for match in re.finditer(rf"\\{macro}(?![a-zA-Z])", text):
        args, _ = arguments(text, match.end(), arity)
        if len(args) == arity and "#" not in args[label]:
            found.append((args[name].strip(), args[label]))
    return found


def arguments(text: str, start: int, count: int) -> tuple[list[str], int]:
    """Also returns the offset past the last; fewer than `count` where the next thing is not a
    brace.
    """
    args, i = [], start
    while len(args) < count:
        while i < len(text) and text[i].isspace():
            i += 1
        if text[i : i + 1] != "{":
            break
        arg, i = braced(text, i)
        args.append(arg)
    return args, i
