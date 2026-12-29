"""The readings of a Markdown document's blocks the gate scans. Every reading after the first only
adds citations, so none can cost a miss; each runs only when a cheap trigger says it could differ.
"""

import bisect
import re

from chitragupta.core import _code_regions
from chitragupta.core.markup import _markdown_inert
from chitragupta.core.markup import _markdown_openers as openers
from chitragupta.core.markup._markdown_inert import MAX_DEPTH, Container
from chitragupta.core.markup._markdown_lines import drop, indent, is_blank, is_setext

# The list markers `ITEM_RE` reads, atomic so its overlapping forms never backtrack.
_MARKER = rf"(?>{openers.MARKER})"
_UNDERLINE_RE = re.compile(r"^[ \t>]*+(?:=++|-++)[ \t]*+\r?$", re.M)
# A line that makes the one above it a heading, a table's header or a term.
_FOLLOWER_RE = re.compile(r"^[ \t>]*+(?:[-=|:+][-=|:+ \t]*+\r?$|[:~][ \t])", re.M)
_BACKTICKS_RE = re.compile(r"`++")
_UNESCAPED_RE = re.compile(r"\\[\s\S]|`++")
# Pandoc reads a list's next item before a heading or a table it would head.
_ITEM_OVER_RULE_RE = re.compile(
    rf"^[ \t>]*+{_MARKER}(?:[ \t][^\n]*+)?\n[ \t>]*+[-=][-= \t|:+]*+\r?$", re.M
)
# A comment closed on its own line, then a border; a border no underline could be, or any in a
# quote; or a line a follower makes a block.
_LINE_COMMENT_RE = re.compile(
    r"^[^\n<]*+<!--(?:(?!-->)[^\n])*+-->(?:[ \t]*+[-=+|][-=+| \t]*+\r?$"
    r"|[^\n]*+\n(?:[ \t]*+>[ \t>]*+-++(?:[ \t]++-++)*+|[ \t]++-++(?:[ \t]++-++)*+"
    r"|-++(?:[ \t]++-++)++)[ \t]*+\r?\n[ \t]*+\S"
    r"|[ \t]*+\r?\n[^\n]*+\n[ \t>]*+(?:[-=|:+][-=|:+ \t]*+\r?$|[:~][ \t]))",
    re.M,
)
_EXAMPLE = r"(?:\(@[\w-]*+\)|@[\w-]*+[.)])"
_TOP_EXAMPLE_RE = re.compile(rf"^ {{0,3}}+{_EXAMPLE}(?=[ \t]|$)", re.M)
_NESTED_EXAMPLE_RE = re.compile(rf"^(?:[ \t]++|[ \t]*+{_MARKER}[ \t]++){_EXAMPLE}(?=[ \t]|$)", re.M)
# Pandoc 3.15 ends a definition's lazy line at a list marker.
_DEFINITION_RE = re.compile(
    rf"^[ \t]{{0,2}}[:~][ \t][^\n]*+\n[ \t]{{0,3}}{_MARKER}(?=[ \t]|$)", re.M
)


def _lazy_indented(source: str) -> bool:
    """An indented line in a quote's lazy run: pandoc drops the indent, so it may not be code."""
    quoted = False
    for line in source.split("\n"):
        if line.lstrip(" \t").startswith(">"):
            quoted = True
        elif not line.strip(" \t\r"):
            quoted = False
        elif quoted and line[:1] in (" ", "\t"):
            return True
    return False


def _above(source: str, follower: "re.Pattern") -> "list[str]":
    """The line above each line `follower` matches: each is read once, so a trigger stays linear."""
    found = []
    for match in follower.finditer(source):
        if match.start():
            found.append(source[source.rfind("\n", 0, match.start() - 1) + 1 : match.start() - 1])
    return found


def _span_open(runs: "list[str]") -> bool:
    """A run opens a code span, and only a run of its own length closes it."""
    opened = 0
    for run in runs:
        opened = len(run) if not opened else (0 if len(run) == opened else opened)
    return len(runs) % 2 == 1 or bool(opened)


def _left_open(line: str) -> bool:
    comment = line.rfind("<!--")
    unescaped = [run for run in _UNESCAPED_RE.findall(line) if run[0] == "`"]
    return (
        _span_open(_BACKTICKS_RE.findall(line))
        or _span_open(unescaped)
        or (comment >= 0 and "-->" not in line[comment:])
    )


def _open_over_underline(source: str) -> bool:
    """A code span or a comment left open above an underline: pandoc may read it as their text."""
    return any(_left_open(line) for line in _above(source, _UNDERLINE_RE))


def _comment_rest(source: str) -> bool:
    """A comment block's rest, which pandoc reads as a new block, may head a table or a heading."""
    return any(
        line[line.find("-->") + 3 :].strip(" \t\r")
        for line in _above(source, _FOLLOWER_RE)
        if "-->" in line
    )


class _NoHeading(Container):
    def _heading(self, row: int) -> "int | None":
        return None


class _NoHeadingOrTable(_NoHeading):
    def _table(self, row: int) -> "int | None":
        return None if is_setext(self.lines, row) else super()._table(row)


class _NextItemFirst(Container):
    _after_item = -1

    def _block(self, row: int) -> int:
        end = super()._block(row)
        # A loose list's next item follows a blank line.
        if self._is_item(row) or (row == self._after_item and is_blank(self.lines[row])):
            self._after_item = end
        return end

    def _is_item(self, row: int) -> bool:
        line = self.lines[row]
        columns, chars = indent(line)
        return columns < 4 and bool(openers.ITEM_RE.match(line.text, chars))

    def _heading(self, row: int) -> "int | None":
        return None if self._next_item(row) else super()._heading(row)

    def _table(self, row: int) -> "int | None":
        return None if self._next_item(row) else super()._table(row)

    def _next_item(self, row: int) -> bool:
        return row == self._after_item and self._is_item(row)


class _LazyEndsAtMarker(Container):
    def _item(self, row: int, marker_end: int, four: bool, listed: bool, prose: int = 0) -> int:
        return super()._item(row, marker_end, four, True, prose)


class _CommentRest(Container):
    """A comment opening a block and closing on a later line is a raw block, and the rest of that
    line starts the next block, inside whatever container holds it.
    """

    _ends: "list[int] | None" = None
    same_line = False
    flush_lazy = True

    def _block(self, row: int) -> int:
        line = self.lines[row]
        columns, chars = indent(line)
        # Pandoc reads `<!-->` and `<!--->` as text, not as a comment's opener.
        opens = columns < 4 and self.depth < MAX_DEPTH and line.text.startswith("<!--", chars)
        opens = opens and line.text[chars + 4 : chars + 6] not in (">", "->")
        stop = self._end(self.offsets[row] + chars) if opens else None
        # Pandoc reads a comment holding another opener as text.
        if stop is None or self.text.find("<!--", self.offsets[row] + chars + 4, stop - 3) >= 0:
            return super()._block(row)
        last = self.row_of(stop - 1)
        cut = stop - self.offsets[last]
        said = bool(self.lines[last].text[cut:].strip(" \t\r"))
        # Split at a one-line comment only where its trigger matches: each split nests a container.
        alone = self.same_line and _LINE_COMMENT_RE.match(self.text, self.offsets[row])
        if last > row and not said and self.same_line:
            self.mark(self.offsets[row] + chars, stop, code=False)
            return last + 1
        if (last == row and not alone) or (last > row and not said):
            return super()._block(row)
        self.mark(self.offsets[row] + chars, stop, code=False)
        rest = [drop(self.lines[last], cut)] if said else []
        rest += self.lines[last + 1 :]
        type(self)(rest, self.depth + 1, self.in_item, self.found).scan()
        return len(self.lines)

    def _end(self, start: int) -> "int | None":
        # Every closer found once per container, so a run of unclosed openers stays linear.
        if self._ends is None:
            self._ends = [match.end() for match in re.finditer("-->", self.text)]
        at = bisect.bisect_left(self._ends, start + 7)
        return self._ends[at] if at < len(self._ends) else None


class _LineComment(_CommentRest):
    """Pandoc ends a block at a comment closed on its own line, and starts the next after it."""

    same_line = True


def _nested_example(source: str) -> bool:
    top = _TOP_EXAMPLE_RE.search(source)
    return bool(top and _NESTED_EXAMPLE_RE.search(source, top.end()))


class _Pandoc315(Container):
    def _container(self, row: int, chars: int, rest: str) -> "int | None":
        if self.depth and openers.EXAMPLE_RE.match(rest):
            return None
        return super()._container(row, chars, rest)


class _FlushLazy(Container):
    flush_lazy = True


_EXTRA = [
    (_open_over_underline, _NoHeading),
    (_open_over_underline, _NoHeadingOrTable),
    (_ITEM_OVER_RULE_RE.search, _NextItemFirst),
    (_DEFINITION_RE.search, _LazyEndsAtMarker),
    (_comment_rest, _CommentRest),
    (_LINE_COMMENT_RE.search, _LineComment),
    (_lazy_indented, _FlushLazy),
    (_nested_example, _Pandoc315),
]


def extra(source: str) -> list[type[Container]]:
    """The readings past the first two that `source` gets, each once."""
    return list(dict.fromkeys(reader for trigger, reader in _EXTRA if trigger(source)))


def prose(text: str, reader: type[Container] = Container) -> tuple[str, set[str]]:
    """Labels are read after LaTeX verbatim blanking, so one inside a verbatim block cannot hide
    `@label` citations from the gate.
    """
    return _markdown_inert.prose(_code_regions.blank_latex_verbatim(text), reader)


def readings(source: str, blanked: str, labels: set[str]) -> list[tuple[str, str, set[str]]]:
    """(text, blanked, labels) of each reading: the first; the second `comment_blocks_split` gives,
    when it differs; and each of `extra`.
    """
    found = [(source, blanked, labels)]
    split = openers.comment_blocks_split(source)
    if split != source:
        found.append((split, *prose(split)))
    return found + [(source, *prose(source, reader)) for reader in extra(source)]
