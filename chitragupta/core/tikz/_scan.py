"""Scanners over a figure's TikZ source where one regex is not enough: inside a label `;` and `(`
are ordinary text. Shared by `_source.py` and `core/figure/_labels.py` so node names and labels
agree.
"""

import re
from typing import NamedTuple

_PATH_RE = re.compile(r"\\(?:draw|path)\b")
NESTING = {"[": 1, "{": 1, "]": -1, "}": -1}
# `at` as a word, which makes the next parenthesised group a position.
_AT_RE = re.compile(r"at\b")


def braced(text: str, start: int) -> tuple[str, int]:
    """The content, and the offset past it. A group left open runs to the end of the text."""
    depth, i = 0, start
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if not depth:
            return text[start + 1 : i], i + 1
        i += 1
    return text[start + 1 :], len(text)


class Declaration(NamedTuple):
    """`label` is `None` where none opens, as with a missing label or `node contents=`. `opens` is
    the offset of the label's `{`, or of the `;` or text end met instead; `end` is past the label.
    """

    options: str
    name: str
    label: str | None
    opens: int
    end: int


def declaration(text: str, start: int) -> Declaration:
    """What follows a `node` or `pic` keyword. The first parenthesised group not introduced by `at`
    is the name, before or after the position (`(b) at (0,-2)`, `at (0,-2) (b)`), and a calc
    `($...$)` is read to its close.
    """
    options, name, after_at, i = [], "", False, start
    while i < len(text) and text[i] not in "{;":
        if text[i] == "[":
            group, i = _bracketed(text, i)
            options.append(group)
            continue
        if text[i] == "(":
            calc = text[i + 1 : i + 2] == "$"
            close = text.find("$)", i) + 1 if calc else text.find(")", i)
            if close <= 0:
                i = len(text)
                break
            name = name or ("" if after_at else text[i + 1 : close].strip())
            after_at, i = False, close
        elif _AT_RE.match(text, i) and not text[i - 1 : i].isalnum():
            after_at = True
        i += 1
    label, end = braced(text, i) if text.startswith("{", i) else (None, i)
    return Declaration(",".join(options), name, label, i, end)


def _bracketed(text: str, start: int) -> tuple[str, int]:
    """As `braced`, for an option group: braces hide a `]`, and an escaped bracket is text."""
    depth, i = 0, start
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        depth += NESTING.get(text[i], 0)
        i += 1
        if not depth:
            return text[start + 1 : i - 1], i
    return text[start + 1 :], len(text)


def path_spans(text: str) -> list[tuple[int, int]]:
    r"""From just after the keyword to its `;`. A `;` in a braced label does not end it, and an
    escaped `\{` or `\;` is text.
    """
    spans = []
    for match in _PATH_RE.finditer(text):
        i = match.end()
        while i < len(text) and text[i] != ";":
            if text[i] == "\\":
                i += 2
                continue
            i = braced(text, i)[1] if text[i] == "{" else i + 1
        spans.append((match.end(), i))
    return spans


def path_bodies(text: str) -> list[str]:
    """With every brace group emptied to `{}`: what is left is the path's options, points and
    operators, never a label's text.
    """
    return [blank_groups(text[start:end]) for start, end in path_spans(text)]


def blank_groups(body: str) -> str:
    out, i = [], 0
    while i < len(body):
        if body[i] == "{":
            i = braced(body, i)[1]
            out.append("{}")
            continue
        out.append(body[i])
        i += 1
    return "".join(out)
