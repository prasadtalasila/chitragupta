"""The place of a quote in a draft: the unit a finding is about. A table row, a code line, a whole
equation, caption or heading, else every sentence the quote touches. Offsets are the text's own, so
CRLF text keeps its line ends inside a place.
"""

import re

from chitragupta.core import sentences
from chitragupta.core.draft.authorship._units import CODE, EQUATION, units
from chitragupta.core.review import _blocks

Span = tuple[int, int]

_CAPTION_TEX = re.compile(r"\\caption\*?(?:\[[^\]]*\])?\{")
_CAPTION_MD = re.compile(
    r"^[ \t]*(?:Table:|:[ \t])[^\n]*|!\[[^\]\n]*\]\([^)\n]*\)(?:\{[^}\n]*\})?", re.M
)
_TABULAR = re.compile(r"\\begin\{(tabular|tabularx|longtable)(\*?)\}.*?\\end\{\1\2\}", re.DOTALL)
_ROW_END = re.compile(r"\\\\(?:\[[^\]]*\])?")
_RULES = re.compile(
    r"(?:\s|\\(?:hline|toprule|midrule|bottomrule|cmidrule(?:\([^)]*\))?\{[^}]*\}|cline\{[^}]*\}))*"
)
_MARKER = re.compile(r"[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+|\\item\b[ \t]*)")


def _after_group(text: str, at: int) -> int:
    """Past the brace group opening at `at`, or the end of the text if it never closes."""
    depth = 0
    index = at
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 1
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if not depth:
                return index + 1
        index += 1
    return len(text)


def _captions(text: str) -> list[Span]:
    return [(m.start(), _after_group(text, m.end() - 1)) for m in _CAPTION_TEX.finditer(text)]


def _body_start(text: str, begin: re.Match) -> int:
    at = begin.end(1) + len(begin.group(2)) + 1
    while text[at] in "{[" and at < begin.end() - 1:
        at = _after_group(text, at) if text[at] == "{" else text.index("]", at) + 1
    return at


def _rows(text: str, table: re.Match) -> list[Span]:
    end = text.rindex("\\end{", 0, table.end())
    found, at = [], _body_start(text, table)
    for row_end in [*(m.end() for m in _ROW_END.finditer(text, at, end)), end]:
        row = text[at:row_end]
        first, last = at + _RULES.match(row).end(), at + len(row.rstrip())
        if first < last:
            found.append((first, last))
        at = row_end
    return found


def _wholes(text: str, latex: bool) -> list[Span]:
    found = [(u.start, u.end) for u in units(text, latex) if u.kind == EQUATION]
    if not latex:
        return found + [m.span() for m in _CAPTION_MD.finditer(text)]
    rows = [row for table in _TABULAR.finditer(text) for row in _rows(text, table)]
    return found + _captions(text) + rows


def _line(text: str, at: int, low: int = 0, high: int | None = None) -> Span:
    start = max(text.rfind("\n", 0, at) + 1, low)
    end = text.find("\n", at)
    end = min(len(text) if end < 0 else end, len(text) if high is None else high)
    return start, start + len(text[start:end].rstrip())


def _sentence(text: str, lines: list[str], at: int) -> Span:
    number = text.count("\n", 0, at) + 1
    held = (b for b in _blocks.spans(lines) if b[0] <= number <= b[1])
    first, last, _ = next(held, (number, number, ""))
    start = sum(len(line) + 1 for line in lines[: first - 1])
    end = sum(len(line) + 1 for line in lines[:last]) - 1
    head = lines[first - 1]
    if (
        _blocks.TABLE_ROW.match(head)
        or _blocks.HEADING.match(head)
        or _blocks.TEX_HEADING.match(head)
    ):
        return _line(text, start)[0], _line(text, end)[1]
    start += _MARKER.match(head).end() if _MARKER.match(head) else 0
    found = [(start + low, start + high) for low, high in sentences.spans(text[start:end])]
    return next((one for one in found if at < one[1]), found[-1])


def _region(text: str, lines: list[str], fixed: list[Span], code: list[Span], at: int) -> Span:
    for low, high in fixed:
        if low <= at < high:
            return low, low + len(text[low:high].rstrip())
    for low, high in code:
        if low <= at < high:
            return _line(text, at, low, high)
    return _sentence(text, lines, at)


def place_of(text: str, start: int, end: int, *, latex: bool) -> Span:
    lines = text.split("\n")
    fixed = _wholes(text, latex)
    code = [(u.start, u.end) for u in units(text, latex) if u.kind == CODE]
    first = _region(text, lines, fixed, code, start)
    last = _region(text, lines, fixed, code, end - 1)
    return min(first[0], last[0]), max(first[1], last[1])
