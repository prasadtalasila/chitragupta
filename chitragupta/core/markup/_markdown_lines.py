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
    return not line.text.strip(" \t\r")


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
    """Pandoc's tables that open with a dashed line, ended as its table parsers end them. The top is
    followed straight away by a row; the next dashed line (of any length, whatever follows it) ends
    the table, unless a row follows that line and another dashed line comes later: then the first
    was the column border under a header, and the later one ends it. Rows are cells, never code.
    """

    def __init__(self, lines: list[Line]) -> None:
        self._lines = lines
        self._borders: "list[int] | None" = None

    def _is_border(self, row: int) -> bool:
        return row < len(self._lines) and bool(_BORDER_RE.match(self._lines[row].text))

    def _is_row(self, row: int) -> bool:
        return (
            row < len(self._lines) and not is_blank(self._lines[row]) and not self._is_border(row)
        )

    def after(self, row: int) -> "int | None":
        """None when no table starts there."""
        if (
            (self._lines[row].text.count("-") < 3 and "--" not in self._lines[row].text)
            or not self._is_border(row)
            or not self._is_row(row + 1)
        ):
            return None
        if self._borders is None:
            self._borders = [k for k in range(len(self._lines)) if self._is_border(k)]
        index = bisect.bisect_left(self._borders, row + 2)
        if index == len(self._borders):
            return None
        first = self._borders[index]
        if self._is_row(first + 1) and index + 1 < len(self._borders):
            return self._borders[index + 1] + 1
        return first + 1


def is_setext(lines: list[Line], row: int) -> bool:
    """The next line underlines this one as a heading: unindented, all `=` or all `-`."""
    return row + 1 < len(lines) and bool(_SETEXT_RE.match(lines[row + 1].text))


def _columns(line: Line) -> list[int]:
    """The column of each character, counted from the line's first, tabs expanded. Pandoc gives an
    ASCII control character no width.
    """
    columns = []
    col = line.col
    for char in line.text:
        columns.append(col - line.col)
        col += TAB_STOP - col % TAB_STOP if char == "\t" else char.isprintable()
    return columns


def simple_table(lines: list[Line], row: int) -> "tuple[int, list[Line]] | None":
    """(row after it, cells) of the table `row` heads: a dashed border under it, then rows to the
    next blank line or dashed line, which it takes. Pandoc cuts every line at the border's columns
    and reads each piece alone, so a code span or a link cannot cross a cut. It cuts by display
    width, so a line with a character outside ASCII yields no cell and stays prose: a cut guessed
    wrong would hide a citation.
    """
    if row + 2 >= len(lines) or is_blank(lines[row + 2]) or _BORDER_RE.match(lines[row + 2].text):
        return None
    border = lines[row + 1]
    if not _BORDER_RE.match(border.text):
        return None
    across = _columns(border)
    starts = [across[match.start()] for match in _DASHES_RE.finditer(border.text)]
    end = row + 2
    while end < len(lines) and not is_blank(lines[end]) and not _BORDER_RE.match(lines[end].text):
        end += 1
    cells = []
    for line in lines[row:end]:
        if not line.text.isascii():
            continue
        columns = _columns(line)
        cuts = [bisect.bisect_left(columns, start) for start in starts] + [len(line.text)]
        col, at = line.col, 0
        for first, last in zip(cuts, cuts[1:]):
            # Each cut's column from the one before it, so a row of many cells stays linear.
            col, at = drop(Line(0, col, line.text[at:first]), first - at).col, first
            cells.append(Line(line.start + first, col, line.text[first:last]))
    return (end + 1 if end < len(lines) and not is_blank(lines[end]) else end), cells


def yaml_end(lines: list[Line], row: int) -> "int | None":
    """The row after a YAML block opening at `row`, at the top level only. Skipped, not blanked:
    pandoc reads its values as Markdown, so a `nocite` list there is citations.
    """
    if lines[row].text.rstrip(" \t\r") != "---" or (row and not is_blank(lines[row - 1])):
        return None
    if row + 1 == len(lines) or is_blank(lines[row + 1]):
        return None
    for end in range(row + 1, len(lines)):
        if lines[end].text.rstrip(" \t\r") in ("---", "..."):
            return end + 1
    return None


def is_term(lines: list[Line], row: int) -> bool:
    """A definition marker follows, straight away or after one blank line: the line is a term,
    which pandoc reads alone. Pandoc's marker has at most two spaces before it.
    """
    after = row + 2 if row + 1 < len(lines) and is_blank(lines[row + 1]) else row + 1
    if after >= len(lines):
        return False
    columns, chars = indent(lines[after])
    return columns < 3 and bool(_DEFINITION_RE.match(lines[after].text, chars))


def item_start(line: Line, marker_end: int, four: bool) -> tuple[int, Line]:
    """(content column, first line) of the list item whose marker ends at `marker_end`. Pandoc's
    column is the marker and the spaces after it, at most four of them; one when five or more open
    indented code. An example list's and a footnote's or definition's (`four`) is four.
    """
    after = drop(line, marker_end)
    gap, gap_chars = indent(after)
    marker = after.col - line.col
    if four:
        return 4, drop(after, gap_chars)
    if gap <= 4 and (gap or is_blank(after)):
        return marker + gap, drop(after, gap_chars)
    return marker + 1, dedent(after, 1)
