"""A draft cut into the sections `draft diff` compares.

A Markdown title (`#`, or underlined with `=`) is not a section; in LaTeX nothing below a
subsection cuts, so one edit is not scattered across paragraphs.
"""

from dataclasses import dataclass, field

from chitragupta.core.draft.dossier._sections import sections
from chitragupta.core.draft.render_output._paths import _MARKDOWN_SUFFIXES

LEADING = "(before the first heading)"

# Breaks `str.splitlines()` honours besides "\n", blanked one-for-one so
# the heading scan counts lines as the gate does.
OTHER_BREAKS = str.maketrans(dict.fromkeys("\r\v\f\x1c\x1d\x1e\x85\u2028\u2029", " "))

# `sections()` levels: `\chapter` 1, `\section` 2, `\subsection` 3.
_TEX_DEEPEST = 3


@dataclass(frozen=True)
class Section:
    """Keyed by (title, occurrence)."""

    title: str
    occurrence: int  # 0 for the first section with this title
    body: str
    # 1-indexed, the heading included. Not part of a section's identity.
    first_line: int = field(default=1, compare=False)
    last_line: int = field(default=1, compare=False)


@dataclass(frozen=True)
class Cut:
    title: str
    level: int
    line: int


def cuts(text: str, suffix: str) -> list[Cut]:
    text = text.translate(OTHER_BREAKS)
    lines = text.split("\n")
    markdown = suffix in _MARKDOWN_SUFFIXES
    found = []
    for heading in sections(text):
        is_md = not lines[heading.start - 1].lstrip().startswith("\\")
        if markdown and is_md and heading.level >= 2:
            found.append(Cut(heading.title, heading.level, heading.start))
        elif not markdown and not is_md and heading.level <= _TEX_DEEPEST:
            found.append(Cut(heading.title, heading.level, heading.start))
    return found


def split(text: str, suffix: str) -> list[Section]:
    """The text above the first heading is a section of its own when it holds anything but
    whitespace.
    """
    lines = text.split("\n")
    headings = cuts(text, suffix)
    starts = [heading.line for heading in headings]
    found = []
    first = starts[0] if starts else len(lines) + 1
    leading = "\n".join(lines[: first - 1]).strip()
    if leading:
        found.append(Section(LEADING, 0, leading, 1, first - 1))
    seen: dict[str, int] = {}
    for heading, end in zip(headings, [*starts[1:], len(lines) + 1]):
        title, start = heading.title, heading.line
        occurrence = seen.get(title, 0)
        seen[title] = occurrence + 1
        body = "\n".join(lines[start : end - 1]).strip("\n")
        found.append(Section(title, occurrence, body, start, end - 1))
    return found


def title_at(split_sections: list[Section], line: int) -> str:
    """`line` is 1-indexed. Only blank lines above the first heading are unsplit; such a line is
    named as above the first heading.
    """
    held = (s.title for s in split_sections if s.first_line <= line <= s.last_line)
    return next(held, LEADING)
