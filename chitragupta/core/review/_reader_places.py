"""The place of a quote in a draft: the unit a finding is about. A table row, a code line, a whole
equation, caption or heading, else every sentence the quote touches. Offsets are the text's own, so
CRLF text keeps its line ends inside a place. A `Layout` works a draft out once for any number of
quotes.
"""

import re
from bisect import bisect_right
from functools import cached_property

from chitragupta.core import sentences
from chitragupta.core.draft.authorship._units import CODE, EQUATION, units
from chitragupta.core.review import _blocks

Span = tuple[int, int]

_OPTION = r"\s*(?:\[[^\]]*\]\s*)?"
_CAPTION_TEX = re.compile(r"\\(?:sub)?caption(?:of\*?\{[^}]*\})?\*?" + _OPTION + r"\{")
_HEADING_TEX = re.compile(
    r"\\(?:part|chapter|(?:sub){0,2}section|(?:sub)?paragraph)\*?" + _OPTION + r"\{"
)
_CAPTION_MD = re.compile(
    r"^[ \t]*(?:Table:|:[ \t])[^\n]*(?:\n(?![ \t\r]*(?:\n|\Z|<!--))[^\n]*)*", re.MULTILINE
)
_IMAGE = re.compile(r"!\[")
_TABULAR = re.compile(r"\\begin\{(tabular|tabularx|longtable)(\*?)\}(.*?)\\end\{\1\2\}", re.DOTALL)
_ROW_TOKEN = re.compile(r"\\\\\*?(?:\[[^\]]*\])?|\\.|[{}]", re.DOTALL)
_RULES = re.compile(
    r"(?:\s|\\(?:hline|toprule|midrule|bottomrule|endfirsthead|endhead|endfoot|endlastfoot"
    r"|cmidrule(?:\([^)]*\))?\{[^}]*\}|cline\{[^}]*\}|addlinespace(?:\[[^\]]*\])?))*"
)
_MARKER = re.compile(r"[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+|\\item\b[ \t]*)")
_BLANK_LINE = re.compile(r"\n[ \t\r]*\n")


def _after(text: str, at: int, limit: int, pair: str = "{}") -> int:
    """Past the group opening at `at`, or `limit` if it never closes there."""
    depth, index = 0, at
    while index < limit:
        char = text[index]
        if char == "\\":
            index += 1
        elif char == pair[0]:
            depth += 1
        elif char == pair[1]:
            depth -= 1
            if not depth:
                return index + 1
        index += 1
    return limit


def _paragraph_end(text: str, at: int) -> int:
    found = _BLANK_LINE.search(text, at)
    return found.start() if found else len(text)


def _groups(text: str, pattern: re.Pattern) -> list[Span]:
    return [
        (m.start(), _after(text, m.end() - 1, _paragraph_end(text, m.end())))
        for m in pattern.finditer(text)
    ]


def _images(text: str) -> list[Span]:
    found = []
    for opener in _IMAGE.finditer(text):
        limit = _paragraph_end(text, opener.end())
        end = _after(text, opener.end() - 1, limit, "[]")
        if text[end : end + 1] != "(":
            continue
        end = _after(text, end, limit, "()")
        if text[end : end + 1] == "{":
            end = _after(text, end, limit)
        found.append((opener.start(), end))
    return found


def _body_start(text: str, start: int, end: int) -> int:
    while start < end and text[start] in "{[":
        start = _after(text, start, end, "{}" if text[start] == "{" else "[]")
    return start


def _rows(text: str, table: re.Match) -> list[Span]:
    at, end = table.span(3)
    at = _body_start(text, at, end)
    found = []
    depth = 0
    ends = []
    for token in _ROW_TOKEN.finditer(text, at, end):
        mark = token.group()
        depth += (mark == "{") - (mark == "}")
        if mark.startswith("\\\\") and depth <= 0:
            ends.append(token.end())
    for row_end in [*ends, end]:
        row = text[at:row_end]
        first, last = at + _RULES.match(row).end(), at + len(row.rstrip())
        if first < last:
            found.append((first, last))
        at = row_end
    return found


def _blanked(text: str, spans: list[Span]) -> str:
    chars = list(text)
    for low, high in spans:
        chars[low:high] = re.sub(r"[^\n]", " ", text[low:high])
    return "".join(chars)


class Layout:
    def __init__(self, text: str, latex: bool) -> None:
        self.text, self.latex = text, latex

    @cached_property
    def lines(self) -> list[str]:
        return self.text.split("\n")

    @cached_property
    def starts(self) -> list[int]:
        found, at = [], 0
        for line in self.lines:
            found.append(at)
            at += len(line) + 1
        return found

    @cached_property
    def blocks(self) -> list[tuple[int, int, str]]:
        return _blocks.spans(self.lines)

    @cached_property
    def _units(self) -> list:
        return units(self.text, self.latex)

    @cached_property
    def code(self) -> list[Span]:
        return [(u.start, u.end) for u in self._units if u.kind == CODE]

    @cached_property
    def fixed(self) -> list[Span]:
        """Equations, captions, headings and rows, read from the text with its code blanked."""
        found = [(u.start, u.end) for u in self._units if u.kind == EQUATION]
        text = _blanked(self.text, self.code)
        if not self.latex:
            return found + [m.span() for m in _CAPTION_MD.finditer(text)] + _images(text)
        rows = [row for table in _TABULAR.finditer(text) for row in _rows(text, table)]
        return found + _groups(text, _CAPTION_TEX) + _groups(text, _HEADING_TEX) + rows

    def _line(self, at: int, low: int = 0, high: int | None = None) -> Span:
        start = max(self.text.rfind("\n", 0, at) + 1, low)
        end = self.text.find("\n", at)
        end = min(len(self.text) if end < 0 else end, len(self.text) if high is None else high)
        return start, start + len(self.text[start:end].rstrip())

    def _sentence(self, at: int) -> Span:
        number = bisect_right(self.starts, at)
        held = (b for b in self.blocks if b[0] <= number <= b[1])
        first, last, _ = next(held, (number, number, ""))
        start, end = self.starts[first - 1], self.starts[last - 1] + len(self.lines[last - 1])
        if _blocks.TABLE_ROW.match(self.lines[first - 1]) or _blocks.HEADING.match(
            self.lines[first - 1]
        ):
            return self._line(start)[0], self._line(end)[1]
        marker = _MARKER.match(self.lines[first - 1])
        start += marker.end() if marker else 0
        found = [(start + low, start + high) for low, high in sentences.spans(self.text[start:end])]
        return next((one for one in found if at < one[1]), found[-1]) if found else self._line(at)

    def region(self, at: int) -> Span:
        for low, high in self.code:
            if low <= at < high:
                return self._line(at, low, high)
        for low, high in self.fixed:
            if low <= at < high:
                return low, low + len(self.text[low:high].rstrip())
        return self._sentence(at)

    def place(self, start: int, end: int) -> Span:
        first, last = self.region(start), self.region(end - 1)
        return min(first[0], last[0]), max(first[1], last[1])


def place_of(text: str, start: int, end: int, *, latex: bool) -> Span:
    return Layout(text, latex).place(start, end)
