"""The line model `_markdown_inert.py` parses block structure with: a container can be stripped of
its prefix and parsed again without any offset moving.
"""

import bisect
import re
from dataclasses import dataclass

TAB_STOP = 4
_CLOSER_RE = re.compile(r"(`{3,}|~{3,})[ \t]*\r?$")
# A dashed table border, which is also a rule.
_BORDER_RE = re.compile(r" {0,3}-+(?:[ \t]+-+)*[ \t]*\r?$")
_DASHES_RE = re.compile(r"-+")
_DEFINITION_RE = re.compile(r"[:~](?=[ \t])")
_SETEXT_RE = re.compile(r"(?:=+|-+)[ \t]*\r?$")


@dataclass(frozen=True)
class Line:
    """`col` is the column the text starts at, for tab stops."""

    start: int
    col: int
    text: str


def document_lines(text: str) -> list[Line]:
    lines = []
    pos = 0
    for raw in text.split("\n"):
        lines.append(Line(pos, 0, raw))
        pos += len(raw) + 1
    return lines


def indent(line: Line) -> tuple[int, int]:
    """(columns, characters)."""
    col = line.col
    count = 0
    for char in line.text:
        if char == " ":
            col += 1
        elif char == "\t":
            col += TAB_STOP - col % TAB_STOP
        else:
            break
        count += 1
    return col - line.col, count


def drop(line: Line, chars: int) -> Line:
    col = line.col
    for char in line.text[:chars]:
        col += TAB_STOP - col % TAB_STOP if char == "\t" else 1
    return Line(line.start + chars, col, line.text[chars:])


def dedent(line: Line, columns: int) -> Line:
    """A tab straddling the cut is consumed whole, leaving the rest less indented than pandoc sees
    it: never enough to make a paragraph read as code.
    """
    col = line.col
    count = 0
    for char in line.text:
        if col - line.col >= columns or char not in " \t":
            break
        col += TAB_STOP - col % TAB_STOP if char == "\t" else 1
        count += 1
    return Line(line.start + count, col, line.text[count:])


def is_blank(line: Line) -> bool:
    return not line.text.strip()


def unquote(line: Line) -> Line:
    _, chars = indent(line)
    inner = drop(line, chars + 1)
    return drop(inner, 1) if inner.text[:1] in (" ", "\t") else inner


class Finder:
    """The answer is remembered, so a run of openers with no closer costs one scan rather than one
    each.
    """

    def __init__(self, text: str, pattern: "re.Pattern") -> None:
        self._text = text
        self._pattern = pattern
        self._asked = -1
        self._found: "re.Match | None" = None

    def find(self, pos: int) -> "re.Match | None":
        if self._asked != -1 and pos >= self._asked:
            if self._found is None or self._found.start() >= pos:
                return self._found
        self._asked = pos
        self._found = self._pattern.search(self._text, pos)
        return self._found


def matching_parens(text: str) -> "dict[int, int]":
    """On its own line, backslash escapes honoured. One pass, so a line of unclosed `[a](` stays
    linear.
    """
    found: dict[int, int] = {}
    stack: list[int] = []
    for match in re.finditer(r"\\.|[()\n]", text):
        char = match.group()
        if char == "(":
            stack.append(match.start())
        elif char == ")":
            if stack:
                found[stack.pop()] = match.start()
        elif char == "\n":
            stack.clear()
    return found


def matching_environments(text: str) -> "dict[int, int]":
    """Offset of the begin -> end of its matching end, nesting honoured, in one pass."""
    found: dict[int, int] = {}
    stack: list[tuple[str, int]] = []
    for match in re.finditer(r"\\(begin|end)\{([A-Za-z*]+)\}", text):
        kind, name = match.groups()
        if kind == "begin":
            stack.append((name, match.start()))
            continue
        for depth in range(len(stack) - 1, -1, -1):
            if stack[depth][0] == name:
                found[stack[depth][1]] = match.end()
                del stack[depth:]
                break
    return found


class FenceClosers:
    """Indexed so an opener finds its closer by lookup."""

    def __init__(self, lines: list[Line]) -> None:
        found: dict = {"`": ([], []), "~": ([], [])}
        for row, line in enumerate(lines):
            columns, chars = indent(line)
            match = _CLOSER_RE.match(line.text, chars) if columns < 4 else None
            if match:
                rows, lengths = found[match.group(1)[0]]
                rows.append(row)
                lengths.append(len(match.group(1)))
        self._index = {}
        for char, (rows, lengths) in found.items():
            longest = lengths[:]
            for k in range(len(longest) - 2, -1, -1):
                longest[k] = max(longest[k], longest[k + 1])
            self._index[char] = (rows, lengths, longest)

    def after(self, row: int, char: str, length: int) -> "int | None":
        """The closers skipped on the way are inside the fence, which the caller then consumes, so
        the walk is paid for once.
        """
        rows, lengths, longest = self._index[char]
        k = bisect.bisect_right(rows, row)
        if k == len(rows) or longest[k] < length:
            return None
        while lengths[k] < length:
            k += 1
        return rows[k]


class TableBorders:
    """Pandoc reads a dashed line followed straight away by a row as the top of a table, closed by a
    dashed line before a blank one; its rows are cells, never indented code. A dashed line with a
    blank line after it is a rule.
    """

    def __init__(self, lines: list[Line]) -> None:
        self._lines = lines
        self._closing: "list[int] | None" = None

    def _is_border(self, row: int) -> bool:
        text = self._lines[row].text
        return bool(_BORDER_RE.match(text)) and text.count("-") >= 3

    def after(self, row: int) -> "int | None":
        """None when no table starts there."""
        lines = self._lines
        if not self._is_border(row) or row + 1 == len(lines) or is_blank(lines[row + 1]):
            return None
        if self._closing is None:
            self._closing = [
                k
                for k in range(len(lines))
                if self._is_border(k) and (k + 1 == len(lines) or is_blank(lines[k + 1]))
            ]
        index = bisect.bisect_left(self._closing, row + 2)
        return self._closing[index] + 1 if index < len(self._closing) else None


def is_setext(lines: list[Line], row: int) -> bool:
    """The next line underlines this one as a heading: unindented, all `=` or all `-`."""
    return row + 1 < len(lines) and bool(_SETEXT_RE.match(lines[row + 1].text))


def _columns(line: Line) -> list[int]:
    """The column of each character, counted from the line's first, tabs expanded."""
    columns = []
    col = line.col
    for char in line.text:
        columns.append(col - line.col)
        col += TAB_STOP - col % TAB_STOP if char == "\t" else 1
    return columns


def simple_table(lines: list[Line], row: int) -> "tuple[int, list[Line]] | None":
    """(row after it, cells) of the table `row` heads: a dashed border under it, then rows to the
    next blank line. Pandoc cuts every line at the border's columns and reads each piece alone, so
    a code span or a link cannot cross a cut. It cuts by display width, so a line with a character
    outside ASCII yields no cell and stays prose: a cut guessed wrong would hide a citation.
    """
    if row + 2 >= len(lines) or is_blank(lines[row + 2]):
        return None
    border = lines[row + 1]
    if not _BORDER_RE.match(border.text):
        return None
    across = _columns(border)
    starts = [across[match.start()] for match in _DASHES_RE.finditer(border.text)]
    end = row + 2
    while end < len(lines) and not is_blank(lines[end]):
        end += 1
    cells = []
    for line in lines[row:end]:
        if not line.text.isascii():
            continue
        columns = _columns(line)
        cuts = [bisect.bisect_left(columns, start) for start in starts] + [len(line.text)]
        for first, last in zip(cuts, cuts[1:]):
            cells.append(Line(line.start + first, drop(line, first).col, line.text[first:last]))
    return end, cells


def is_term(lines: list[Line], row: int) -> bool:
    """A definition marker follows, straight away or after one blank line: the line is a term,
    which pandoc reads alone.
    """
    after = row + 2 if row + 1 < len(lines) and is_blank(lines[row + 1]) else row + 1
    if after >= len(lines):
        return False
    columns, chars = indent(lines[after])
    return columns < 4 and bool(_DEFINITION_RE.match(lines[after].text, chars))
