"""The points of a skeleton draft: paragraphs that open with a marker, one line each, with what
supports them.
"""

import re
from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path
from typing import Literal, NamedTuple, get_args

from chitragupta.core.draft import _markdown_inert, citation_gate
from chitragupta.core.draft.dossier._sections import Section, sections
from chitragupta.core.references_section import REFERENCE_TITLE

Kind = Literal[
    "point",
    "figure",
    "table",
    "example",
    "exercise",
    "gap",
    "result",
    "serves",
    "not_grounded",
    "unused_pick",
]

LABELS: dict[str, Kind] = dict(
    zip(
        (
            "Point",
            "Figure idea",
            "Table idea",
            "Worked example",
            "Exercise",
            "Gap",
            "Your result",
            "Serves",
            "Not grounded",
            "Unused pick",
        ),
        get_args(Kind),
        strict=True,
    )
)
_NAMES = "|".join(LABELS)
_MD_MARKER = re.compile(rf"^ {{0,3}}\*\*({_NAMES}):\*\*(.*)$")
_TEX_MARKER = re.compile(rf"^\s*(?:\\noindent\s*)?\\textbf\{{({_NAMES}):\}}(.*)$")
# Near enough to a marker that swallowing the line into the entry above would lose a point in
# silence: it opens a paragraph of its own, reported as unparsed.
_ALMOST = re.compile(rf"^[\s>*_+-]*(?:\\[A-Za-z]+\s*\{{?)*\s*(?:{_NAMES})[\s*_}}]*:", re.IGNORECASE)

_NUMBER = r"(?:\d+(?:\.\d+)*[.)]?\s+)?"
_OBJECTIVES = re.compile(rf"^{_NUMBER}(?:Before You Start|Learning Objectives)$", re.IGNORECASE)
_REFERENCES = re.compile(rf"^{REFERENCE_TITLE}$", re.IGNORECASE)
_UNCITED = re.compile(r"\(uncited\)\.?$", re.IGNORECASE)
_FRONT_MATTER = re.compile(r"\A---[ \t]*\n(?:.*\n)*?(?:---|\.\.\.)[ \t]*(?:\n|\Z)")
_TEX_LABEL = re.compile(r"^\s*\\label\{[^}]*\}\s*$")
_INLINE_CODE = re.compile(r"^(`+)[^`].*\1$")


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
    entries: tuple[Entry, ...] = ()
    unparsed: tuple[tuple[int, str], ...] = ()


class Block(NamedTuple):
    """`code` is a fenced, indented or verbatim line; `plain` one of Before You Start's or the
    References'.
    """

    section: str
    line: int
    lines: tuple[str, ...]
    plain: bool = False
    code: bool = False


def _folded(text: str) -> str:
    return " ".join(text.split())


def _normal(text: str) -> str:
    # One line ending, so `sections` and the citation scan count lines alike.
    return "\n".join(text.splitlines())


def _inert_markdown(text: str) -> dict[int, bool]:
    """Line -> whether it is code; a comment's line is not."""
    code = set(_markdown_inert.non_prose_spans(text, code_only=True))
    lines = text.split("\n")
    starts = [0, *accumulate(len(line) + 1 for line in lines)]
    found = {}
    for start, end in _markdown_inert.non_prose_spans(text):
        number = bisect_right(starts, start)
        line, at = lines[number - 1], starts[number - 1]
        lead = len(line) - len(line.lstrip())
        whole = start <= at + lead and end >= at + len(line.rstrip())
        if line.strip() and whole and not _INLINE_CODE.match(line.strip()):
            found[number] = (start, end) in code
    front = _FRONT_MATTER.match(text)
    if front:
        found |= dict.fromkeys(range(1, front.group().count("\n") + 1), False)
    return found


def _inert_latex(text: str) -> dict[int, bool]:
    blanked = citation_gate._blank_code(text, latex=True).split("\n")
    return {
        number: not line.lstrip().startswith("%")
        for number, (line, left) in enumerate(zip(text.split("\n"), blanked), 1)
        if line.strip() and not left.strip()
    }


def marker(line: str, latex: bool) -> tuple[Kind, str] | None:
    found = (_TEX_MARKER if latex else _MD_MARKER).match(line)
    return (LABELS[found.group(1)], _folded(found.group(2))) if found else None


class _Splitter:
    def __init__(self, latex: bool) -> None:
        self.latex = latex
        self.section = Section("", 0, 0, 0)
        self.exempt: int | None = None
        self.first = 0
        self.held: list[str] = []

    def flush(self) -> Iterator[Block]:
        if self.held:
            plain = self.exempt is not None
            yield Block(self.section.title, self.first, tuple(self.held), plain=plain)
        self.held = []

    def head(self, section: Section) -> None:
        self.section = section
        if self.exempt is not None and section.level <= self.exempt:
            self.exempt = None
        opens = _OBJECTIVES.match(section.title) or _REFERENCES.match(section.title)
        if self.exempt is None and opens:
            self.exempt = section.level

    def take(self, number: int, line: str) -> Iterator[Block]:
        if marker(line, self.latex) or _ALMOST.match(line):
            yield from self.flush()
        if not self.held:
            self.first = number
        self.held.append(line)


def blocks(draft: Path, text: str) -> Iterator[Block]:
    """Every paragraph and every line of code, in order; headings, comments and front matter are
    neither.
    """
    text = _normal(text)
    latex = citation_gate.is_latex(draft)
    inert = _inert_latex(text) if latex else _inert_markdown(text)
    headings = {section.start: section for section in sections(text)}
    splitter = _Splitter(latex)
    for number, line in enumerate(text.split("\n"), 1):
        code = inert.get(number)
        if number in headings and code is None:
            yield from splitter.flush()
            splitter.head(headings[number])
        elif code is not None or not line.strip():
            yield from splitter.flush()
            if code:
                yield Block(splitter.section.title, number, (line,), code=True)
        elif not (latex and _TEX_LABEL.match(line)):
            yield from splitter.take(number, line)
    yield from splitter.flush()


def _entry(block: Block, kind: Kind, text: str, cited: list[tuple[int, str]]) -> Entry:
    support = _folded(" ".join(block.lines[1:]))
    inside = range(block.line, block.line + len(block.lines))
    return Entry(
        kind=kind,
        text=text,
        support=support,
        citekeys=tuple(dict.fromkeys(key for line, key in cited if line in inside)),
        uncited=bool(_UNCITED.search(support or text)),
        section=block.section,
        line=block.line,
        last=block.line + len(block.lines) - 1,
    )


def parse(draft: Path, text: str) -> Parsed:
    """Before You Start and the References are ordinary text, and so is code: neither is parsed or
    reported.
    """
    latex = citation_gate.is_latex(draft)
    cited = citation_gate.extract_citekeys(_normal(text), latex=latex)
    entries, unparsed = [], []
    for block in blocks(draft, text):
        if block.plain or block.code:
            continue
        opened = marker(block.lines[0], latex)
        if opened and opened[1]:
            entries.append(_entry(block, *opened, cited))
        else:
            unparsed.append((block.line, _folded(" ".join(block.lines))))
    return Parsed(tuple(entries), tuple(unparsed))


def marker_lines(draft: Path, text: str) -> list[tuple[int, Kind]]:
    """Every marker outside code, wherever it is."""
    latex = citation_gate.is_latex(draft)
    found = ((b.line, marker(b.lines[0], latex)) for b in blocks(draft, text) if not b.code)
    return [(line, opened[0]) for line, opened in found if opened]


def has_body(draft: Path, text: str) -> bool:
    """Whether it holds more than a title and headings."""
    return next(blocks(draft, text), None) is not None


def objectives(draft: Path, text: str) -> list[tuple[int, str]]:
    """The list items of Before You Start or Learning Objectives, each with its line, in order."""
    inside, found = None, []
    text = _normal(text)
    headings = {section.start: section for section in sections(text)}
    for number, line in enumerate(text.split("\n"), 1):
        head = headings.get(number)
        if head and (inside is None or head.level <= inside):
            inside = head.level if _OBJECTIVES.match(head.title) else None
        item = re.match(r"^\s*(?:[-*+]|\d+[.)]|\\item)\s+(\S.*)$", line)
        if inside is not None and item:
            found.append((number, _folded(item.group(1))))
    return found
