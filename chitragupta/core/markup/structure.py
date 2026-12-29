r"""The one reader of a draft's structure: its headings, its fenced code and its reference list.

Markdown is read as pandoc reads it, but for what `docs/ARCHITECTURE.md` lists. What is code or a
comment is asked of the scan the citation gate decides with, which this module never changes.
A caller states its own limits, a level or a command, as a filter over `read`.
"""

import re
from bisect import bisect_right
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from itertools import accumulate
from typing import Literal

from chitragupta.core.markup import code_regions
from chitragupta.core.markup._latex_cites import WS
from chitragupta.core.markup._markdown_lines import _SETEXT_RE
from chitragupta.core.markup._markdown_openers import FENCE_RE, ITEM_RE
from chitragupta.core.markup._shown import markdown_views, tex_shown
from chitragupta.core.markup.tex_comments import strip_comments

# What pandoc reads after a heading's own words: closing hashes, and attributes on either side.
_ATTRIBUTE = r"(?:-|[#.][^\s{}]+|[^\s{}=]+=(?:\"[^\"\n{}]*\"|[^\s\"{}]+))"
_ATTRIBUTES = rf"\{{[ \t]*{_ATTRIBUTE}(?:[ \t]+{_ATTRIBUTE})*[ \t]*\}}"
_CLOSING = rf"(?:[ \t]*{_ATTRIBUTES})?(?:[ \t]+#+)?(?:[ \t]*{_ATTRIBUTES})?"
# Always matched whole: what is done with a reference list is destructive. `[ \t]`, not `\s`, or a
# title could run onto the next line. A letter or a Roman numeral needs its `.` or `)`.
_REFERENCE_TITLE_RE = re.compile(
    r"(?:(?:\d+(?:\.\d+)*[.)]?|(?:[A-Z]|[IVXLC]+)[.)])[ \t]*)?"
    r"(?:References|Bibliography|Works[ \t]+cited)" + _CLOSING,
    re.IGNORECASE,
)
_CLOSING_RE = re.compile(rf"{_CLOSING}[ \t]*$")

# A comment in a dossier's own files, which no renderer reads. In a draft, `read` answers.
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)

TEX_LEVELS = {"chapter": 1, "section": 2, "subsection": 3, "subsubsection": 4, "paragraph": 5}
_COMMAND = r"\\(chapter|(?:sub){0,2}section|paragraph)\*?"
# An optional argument ends at the first `]` outside a brace group.
_OPTION = r"\[(?:[^\]{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\]"
_COMMAND_RE = re.compile(rf"{_COMMAND}(?:{WS}{_OPTION})?{WS}\{{")
_HASH_RE = re.compile(r"(#{1,6})[ \t]+(.*)")
# What misses being a heading by its spaces alone.
_NEARLY_RE = re.compile(r"( {0,3})#{1,6}(?!#)[ \t]*(\S.*)")
# One line asked alone, by a caller that holds no more than the line; parts of a larger pattern.
HASH_LINE = r"#{1,6}[ \t]"
TEX_LINE = rf"[ \t]*{_COMMAND.replace('(chapter', '(?:chapter')}[ \t]*(?:{_OPTION}[ \t]*)?\{{"

_BLANK_LINE_RE = re.compile(r"\n[ \t]*\n")
_BARE_FENCE_RE = re.compile(r"[ \t]*(?:`+|~+)[ \t]*\r?$")


@dataclass(frozen=True)
class Heading:
    """`text` is `source[start:end]`, the words as written, and `at` where the heading starts.
    `line` and `last` are its first and last line, from 1, without an underline. `closed` is False
    for a LaTeX title with no `}`.
    """

    line: int
    last: int
    level: int
    kind: Literal["hash", "underlined", "tex"]
    text: str
    at: int
    start: int
    end: int
    command: str = ""
    closed: bool = True

    @property
    def title(self) -> str:
        if self.kind == "tex" and "\n" in self.text:
            return " ".join(strip_comments(self.text).split())
        return self.text.strip().rstrip("#").rstrip() if self.kind == "hash" else self.text.strip()


class _Rows:
    """Rows as `str.splitlines` cuts them, which is how every caller counts."""

    def __init__(self, text: str) -> None:
        self.lines = text.splitlines(keepends=True)
        self.starts = [0, *accumulate(map(len, self.lines))]

    def of(self, offset: int) -> int:
        return bisect_right(self.starts, offset) - 1

    def cut(self, other: str) -> list[str]:
        """`other`, a blanked copy, by these rows: blanking takes out a form feed's line break."""
        pairs = zip(self.starts, self.starts[1:])
        return [other[start:end].rstrip("\r\n") for start, end in pairs]


def blank_span(text: str, start: int, end: int) -> str:
    """Newlines are kept."""
    return text[:start] + re.sub(r"[^\n]", " ", text[start:end]) + text[end:]


def code_blanked(text: str) -> str:
    """A Markdown text with its code blanked, as `citation_gate._blank_code` does it, from the scan
    `read` shares: a caller that asks both pays once.
    """
    return markdown_views(text)[0]


def _closing(text: str, at: int, stop: int) -> "int | None":
    depth = 1
    while at < stop:
        if text[at] == "\\":
            at += 2
            continue
        depth += {"{": 1, "}": -1}.get(text[at], 0)
        if not depth:
            return at
        at += 1
    return None


def tex_headings(text: str, shown: str) -> Iterator[Heading]:
    """Every sectioning command, wherever it stands on its line. A title runs to its brace, over a
    line break but not a blank line; with none, to the end of its line.
    """
    rows = _Rows(text)
    for match in _COMMAND_RE.finditer(shown):
        start, row = match.end(), rows.of(match.end())
        blank = _BLANK_LINE_RE.search(shown, start)
        end = _closing(shown, start, blank.start() if blank else len(shown))
        closed = end is not None
        if end is None:
            stop = rows.starts[row] + len(rows.lines[row].rstrip("\r\n"))
            end = _closing(text, start, stop) or stop
        name, first = match.group(1), rows.of(match.start()) + 1
        said = (text[start:end], match.start(), start, end, name, closed)
        yield Heading(first, rows.of(end) + 1, TEX_LEVELS[name], "tex", *said)


def chapters(text: str, *, latex: bool) -> list[Heading]:
    """Every `\\chapter`, whatever stands before it on its line. A Markdown text may hold one."""
    shown = tex_shown(text) if latex else markdown_views(text)[1]
    return [each for each in tex_headings(text, shown) if each.command == "chapter"]


def _opens_line(shown: str, heading: Heading) -> bool:
    return not shown[shown.rfind("\n", 0, heading.at) + 1 : heading.at].strip(" \t")


def _underline(plain: list[str], row: int) -> "int | None":
    """1 under `=`, 2 under `-`. Pandoc reads the words only after a blank line, so a rule under a
    wrapped line is no underline.
    """
    above = row == 0 or not plain[row - 1].strip()
    if not (plain[row].strip() and above and row + 1 < len(plain)):
        return None
    below = plain[row + 1]
    return (1 if below.startswith("=") else 2) if _SETEXT_RE.match(below) else None


def _says(shown: str, line: str) -> bool:
    """Whether a line has words an underline makes a heading of. A comment closed on its own line
    does, with no words: pandoc makes an empty heading of it.
    """
    line = line.strip()
    return bool(shown.strip()) or (line.startswith("<!--") and line.endswith("-->"))


def _markdown_headings(text: str, shown: str) -> Iterator[Heading]:
    rows = _Rows(text)
    plain = rows.cut(markdown_views(text)[0])
    for row, line in enumerate(rows.lines):
        at, said = rows.starts[row], line.splitlines()[0]
        words, end = shown[at : at + len(said)], at + len(said)
        found = _HASH_RE.match(said) if words.startswith("#") else None
        if found:
            start, level = at + found.start(2), len(found.group(1))
            yield Heading(row + 1, row + 1, level, "hash", found.group(2), at, start, end)
        elif _says(words, said) and (level := _underline(plain, row)):
            yield Heading(row + 1, row + 1, level, "underlined", said, at, at, end)


@lru_cache(maxsize=32)
def _read(text: str, latex: bool) -> tuple[Heading, ...]:
    shown = tex_shown(text) if latex else markdown_views(text)[1]
    found = [each for each in tex_headings(text, shown) if _opens_line(shown, each)]
    if not latex:
        taken = {each.line for each in found}
        found += [each for each in _markdown_headings(text, shown) if each.line not in taken]
    return tuple(sorted(found, key=lambda each: each.start))


def read(text: str, *, latex: bool = False) -> tuple[Heading, ...]:
    """The headings, in order. A Markdown text's hold its raw `\\section` lines too, which the PDF
    prints as headings.
    """
    return _read(text, latex)


def code_bodies(text: str, *, indent: int | None = None) -> "list[tuple[int, str]]":
    """`(first line, body)` of each fenced block, without its fences. A fence that pandoc reads as
    text, such as one never closed, is none; one in a comment is one, and one in a block quote is
    not. `indent` is the most columns a fence may have before it.
    """
    lines, shown = text.split("\n"), markdown_views(text)[1].split("\n")
    found = []
    for first, body in code_regions.fenced_bodies(text):
        opener, closer = first - 2, first - 1 + body.count("\n")
        mark = lines[opener].lstrip(" \t")
        near = indent is None or len(lines[opener]) - len(mark) <= indent
        whole = FENCE_RE.match(mark) and _BARE_FENCE_RE.match(lines[closer])
        if near and whole and not shown[opener].strip():
            found.append((first, body))
    return found


def code_rows(text: str, *, indent: int | None = None) -> set[int]:
    """The lines `code_bodies` covers, from 1, the fences included, counted as `read` counts."""
    rows, breaks = _Rows(text), [match.end() for match in re.finditer("\n", text)]
    starts = [0, *breaks, len(text)]
    found: set[int] = set()
    for first, body in code_bodies(text, indent=indent):
        closer = first - 1 + body.count("\n")
        found.update(range(rows.of(starts[first - 2]) + 1, rows.of(starts[closer]) + 2))
    return found


def is_reference_title(title: str) -> bool:
    """Whether a heading's words open the reference list."""
    return _REFERENCE_TITLE_RE.fullmatch(title.strip()) is not None


def plain_title(title: str) -> str:
    """A heading's own words, folded, to compare two of them by."""
    return " ".join(_CLOSING_RE.sub("", title.strip(), count=1).split()).casefold()


def markdown_rows(text: str) -> dict[int, str]:
    """Each Markdown heading's row, from 0, and its words outside code. A heading with none is left
    out, and so is raw LaTeX.
    """
    plain = code_blanked(text)
    words = {each.line - 1: plain[each.start : each.end] for each in read(text) if not each.command}
    return {row: said.strip() for row, said in words.items() if said.strip()}


def _in_item(shown: list[str], row: int) -> bool:
    """Whether an indented line stands in a list item: under a marker, with nothing between them
    that is indented less than the line but another marker.
    """
    indent = len(shown[row]) - len(shown[row].lstrip(" "))
    for line in reversed(shown[:row]):
        rest = line.lstrip(" ")
        margin = len(line) - len(rest)
        if not rest.strip() or margin >= indent:
            continue
        marker = ITEM_RE.match(rest)
        if marker:
            gap = len(rest) - marker.end() - len(rest[marker.end() :].lstrip(" "))
            if margin + marker.end() + (gap if gap <= 4 else 1) <= indent:
                return True
        indent = margin
        if not indent:
            break
    return False


def sections_titled(text: str, opens: Callable[[str], bool]) -> list[tuple[int, int]]:
    """Rows from 0, `[start, end)`, of each Markdown section whose title `opens` accepts, up to the
    next heading of any level. `##References` and one with up to three spaces before it, which
    pandoc reads as text, open the reference list: not finding it would add a second one below it.
    """
    shown, rows = _Rows(text).cut(markdown_views(text)[1]), markdown_rows(text)
    starts = {row for row, title in rows.items() if opens(title)}
    for row, line in enumerate(shown):
        near = None if row in rows else _NEARLY_RE.match(line)
        if near and opens(near.group(2)):
            indent = len(near.group(1))
            if not indent or (is_reference_title(near.group(2)) and not _in_item(shown, row)):
                starts.add(row)
    ends = sorted(rows)
    found = []
    for start in sorted(starts):
        after = bisect_right(ends, start)
        found.append((start, ends[after] if after < len(ends) else len(shown)))
    return found


def references(text: str) -> "tuple[int, int] | None":
    """The reference list of a Markdown text, or None. The first one: a second stays text."""
    return next(iter(sections_titled(text, is_reference_title)), None)


def reference_span(text: str) -> tuple[int, int]:
    """The offsets of a Markdown text's reference list; an empty span at its end if it has none."""
    starts = _Rows(text).starts
    first, last = references(text) or (len(starts) - 1, len(starts) - 1)
    return starts[first], starts[last]


def without_references(text: str) -> str:
    """The reference list blanked, and what follows it kept."""
    return blank_span(text, *reference_span(text))
