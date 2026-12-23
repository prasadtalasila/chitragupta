"""Dropping a chapter number that an authored heading states itself, since the `book` class numbers
chapters too.

Dropped here, not in the draft: a standalone render needs the heading's number, and editing the
draft would turn every unit from `accepted` to `stale`. A separator is required (`Chapters and
Verses` is untouched), and only level-1 headings are read.
"""

import re

from chitragupta.core.draft import citation_gate

# Unanchored: shared with `style_headings.py`, so a heading this drops is one that check reports
# and vice versa.
SELF_NUMBERED_TITLE = re.compile(r"(?:Chapter\s+\d+|Appendix\s+[A-Z])\s*(?::|\.|--|[–—])\s*")

# Roman or arabic. What follows is required, or a part titled only "Part I:" would print no title.
_SELF_NUMBERED_PART = re.compile(r"Part\s+(?:[IVX]+|\d+)\s*(?::|\.|--|[–—])\s*(?=\S)")

# `[ \t]` after the single `#` keeps `##` out.
_MARKDOWN_HEADING = re.compile(rf"(?m)^(#[ \t]+){SELF_NUMBERED_TITLE.pattern}")

# Optional short title and starred form; shared with `style_headings.py` so the two cannot drift.
CHAPTER_COMMAND = r"\\chapter\*?(?:\[[^\]]*\])?\{"

# Only the braced title is rewritten: the short title is the author's contents line.
_LATEX_CHAPTER = re.compile(rf"({CHAPTER_COMMAND}){SELF_NUMBERED_TITLE.pattern}")


def unnumbered(text: str, latex: bool = False) -> str:
    """Matched on a code-blanked copy (offsets preserved), so a heading-like line in a code sample
    is never rewritten. In LaTeX a backtick is an open quote, so `latex` picks the blanking rules.
    """
    scannable = citation_gate._blank_code(text, latex=latex)
    cuts = sorted(
        (found.end(1), found.end())
        for pattern in (_MARKDOWN_HEADING, _LATEX_CHAPTER)
        for found in pattern.finditer(scannable)
    )
    kept, last = [], 0
    for start, end in cuts:
        kept.append(text[last:start])
        last = end
    kept.append(text[last:])
    return "".join(kept)


def unnumbered_part(title: str) -> str:
    found = _SELF_NUMBERED_PART.match(title)
    return title[found.end() :] if found else title
