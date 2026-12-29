"""The points of a skeleton draft: paragraphs that open with a marker, one line each, with what
supports them.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier._points_markers import (
    Kind,
    inside,
    left_in,
    marker,
    opens,
)
from chitragupta.core.draft.dossier._points_text import Lines, normal
from chitragupta.core.draft.dossier._sections import Section
from chitragupta.core.markup.structure import Heading, is_reference_title, read
from chitragupta.core.wording import one_line

NUMBER = r"(?:\d+(?:\.\d+)*[.)]?\s+)?"
_ORDINARY = re.compile(rf"^{NUMBER}(?:Before You Start|Learning Objectives)$", re.IGNORECASE)
_UNCITED = re.compile(r"\(uncited\)\.?$", re.IGNORECASE)
_TEX_LABEL = re.compile(r"^\s*\\label\{[^}]*\}\s*$")


@dataclass(frozen=True)
class Entry:
    kind: Kind
    text: str
    support: str
    citekeys: tuple[str, ...]
    uncited: bool
    section: str
    line: int
    last: int


@dataclass(frozen=True)
class Parsed:
    """`ordinary` are the paragraphs of Before You Start, as if each were a point: where an author
    may have moved one's words.
    """

    entries: tuple[Entry, ...] = ()
    unparsed: tuple[tuple[int, str], ...] = ()
    ordinary: tuple[Entry, ...] = ()


class Block(NamedTuple):
    """`code` is a fenced or verbatim line, or an indented one that holds no marker; `plain` one of
    Before You Start's or the References'. `shown` are the lines a marker is looked for in: without
    code, comments and LaTeX headings.
    """

    section: str
    line: int
    lines: tuple[str, ...]
    shown: tuple[str, ...]
    plain: bool = False
    code: bool = False


class _Splitter:
    def __init__(self, latex: bool) -> None:
        self.latex = latex
        self.section = Section("", 0, 0, 0)
        self.exempt: int | None = None
        self.first = 0
        self.held: list[tuple[str, str]] = []

    def flush(self) -> Iterator[Block]:
        if self.held:
            lines, shown = zip(*self.held)
            yield Block(self.section.title, self.first, lines, shown, self.exempt is not None)
        self.held = []

    def head(self, section: Section, line: str, after: str) -> Iterator[Block]:
        yield from self.flush()
        self.section = section
        if self.exempt is not None and section.level <= self.exempt:
            self.exempt = None
        ordinary = _ORDINARY.match(section.title) or is_reference_title(section.title)
        if self.exempt is None and ordinary:
            self.exempt = section.level
        if after.strip():
            yield from self.take(section.start, line, after)
        elif inside(section.title) is not None:
            yield Block(section.title, section.start, (line,), (section.title,))

    def take(self, number: int, line: str, shown: str) -> Iterator[Block]:
        if marker(line, self.latex) or opens(shown):
            yield from self.flush()
        if not self.held:
            self.first = number
        self.held.append((line, shown))


def _after(heading: Heading, text: str, shown: str) -> str:
    """What the last line of a LaTeX heading holds after it but for a label, in its own columns."""
    if heading.kind != "tex" or not heading.closed:
        return ""
    rest = shown[heading.end + 1 - (text.rfind("\n", 0, heading.end) + 1) :]
    rest = re.sub(r"\\label\{[^}]*\}", lambda label: " " * len(label[0]), rest)
    return rest.rjust(len(shown))


def blocks(draft: Path, text: str) -> Iterator[Block]:
    """Every paragraph and every line of code, in order; headings, comments and front matter are
    neither, unless a heading's line holds more than the heading.
    """
    text = normal(text)
    latex = citation_gate.is_latex(draft)
    held = Lines(text, latex)
    headings = {each.last: each for each in read(text, latex=latex)}
    titles = {row for each in headings.values() for row in range(each.line, each.last)}
    splitter = _Splitter(latex)
    for number, line in enumerate(held.raw, 1):
        code, shown = held.inert.get(number), held.shown[number - 1]
        moved = number in held.indented and (
            splitter.held or opens(line) or inside(line) is not None
        )
        if number in titles:
            continue
        if number in headings and code is None:
            head = headings[number]
            section = Section(head.title, head.level, number, number)
            yield from splitter.head(section, line, _after(head, text, shown))
        elif moved:
            yield from splitter.take(number, line, line)
        elif code is not None or not line.strip():
            yield from splitter.flush()
            if code:
                yield Block(splitter.section.title, number, (line,), (shown,), code=True)
        elif not (latex and _TEX_LABEL.match(line)):
            yield from splitter.take(number, line, shown)
    yield from splitter.flush()


def _entry(block: Block, kind: Kind, text: str, cited: list[tuple[int, str]]) -> Entry:
    support = one_line(" ".join(block.lines[1:]))
    within = range(block.line, block.line + len(block.lines))
    return Entry(
        kind=kind,
        text=text,
        support=support,
        citekeys=tuple(dict.fromkeys(key for line, key in cited if line in within)),
        uncited=bool(_UNCITED.search(support or text)),
        section=block.section,
        line=block.line,
        last=block.line + len(block.lines) - 1,
    )


def _joined(block: Block, latex: bool) -> Iterator[tuple[int, str]]:
    """Each line of an entry that holds another's marker, from that marker on."""
    own = block.lines[0].index(":") + len(":}" if latex else ":**")
    for at, (line, shown) in enumerate(zip(block.lines, block.shown)):
        found = inside(shown, 0 if at else own)
        if found is not None:
            yield block.line + at, one_line(line[found:])


def parse(draft: Path, text: str) -> Parsed:
    """Before You Start and the References are ordinary text, and so is code: none is parsed, and
    only a marker in it is reported.
    """
    latex = citation_gate.is_latex(draft)
    cited = citation_gate.extract_citekeys(normal(text), latex=latex)
    entries, unparsed, ordinary = [], [], []
    for block in blocks(draft, text):
        whole = one_line(" ".join(block.lines))
        opened = marker(block.lines[0], latex)
        if block.code:
            continue
        if block.plain and not any(kind for line in block.shown for kind in left_in(line)):
            ordinary.append(_entry(block, "point", one_line(block.lines[0]), cited))
        elif opened and opened[1] and not block.plain:
            entries.append(_entry(block, *opened, cited))
            unparsed.extend(_joined(block, latex))
        else:
            unparsed.append((block.line, whole))
    return Parsed(tuple(entries), tuple(unparsed), tuple(ordinary))


def marker_lines(draft: Path, text: str) -> list[tuple[int, Kind]]:
    """Every marker, or what is near one, outside code, wherever it is."""
    return [
        (block.line + at, kind)
        for block in blocks(draft, text)
        if not block.code
        for at, shown in enumerate(block.shown)
        for kind in dict.fromkeys(left_in(shown))
    ]


def has_body(draft: Path, text: str) -> bool:
    """Whether it holds more than a title and headings."""
    return next(blocks(draft, text), None) is not None
