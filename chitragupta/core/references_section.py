"""Where a draft's References section starts and ends, for callers that need no ledger."""

import re

from chitragupta.core.draft import citation_gate
from chitragupta.core.markup._markdown_lines import _SETEXT_RE


# The References heading, bare or numbered, at any heading level; multi-level, or a book's
# bibliography is scanned as prose.
# Shared with `core/review/_claims.py` and `style_typeset.py` so all three agree on which words
# open a bibliography. Every caller anchors it at both ends, as their actions are destructive. `[
# \t]`, not `\s`, so DOTALL cannot run a title onto the next line. A letter or Roman-numeral number
# needs its `.` or `)`.
_ATTRIBUTE = r"(?:-|[#.][^\s{}]+|[^\s{}=]+=(?:\"[^\"\n{}]*\"|[^\s\"{}]+))"
_ATTRIBUTES = rf"\{{[ \t]*{_ATTRIBUTE}(?:[ \t]+{_ATTRIBUTE})*[ \t]*\}}"
# What Pandoc reads after a heading's own words: closing hashes, and attributes on either side.
_CLOSING = rf"(?:[ \t]*{_ATTRIBUTES})?(?:[ \t]+#+)?(?:[ \t]*{_ATTRIBUTES})?"
REFERENCE_TITLE = (
    r"(?:(?:\d+(?:\.\d+)*[.)]?|(?:[A-Z]|[IVXLC]+)[.)])[ \t]*)?"
    r"(?:References|Bibliography|Works[ \t]+cited)" + _CLOSING
)
_HEADING_RE = re.compile(rf"^#{{1,6}}[ \t]*{REFERENCE_TITLE}[ \t]*$", re.IGNORECASE)


_TITLE_RE = re.compile(REFERENCE_TITLE, re.IGNORECASE)

# Any level: a heading nested under References still ends it.
_ANY_HEADING_RE = re.compile(r"^#{1,6}\s")


# Pandoc's metadata block opens the document or follows a blank line, which tells it from a
# heading's underline, and its next line is not blank, which tells it from a horizontal rule.
METADATA_BLOCK_RE = re.compile(
    r"(?:\A|\n[ \t]*\n)---[ \t]*\n(?=\S)(.*?)^(?:---|\.\.\.)[ \t]*$", re.M | re.S
)


def setext_level(blanked: list[str], row: int) -> int | None:
    """1 under `=`, 2 under `-`. Pandoc reads `row` as a setext heading's text only after a blank
    line, so a rule under a wrapped line is not one.
    """
    if not (
        blanked[row].strip()
        and (row == 0 or not blanked[row - 1].strip())
        and row + 1 < len(blanked)
        and _SETEXT_RE.match(blanked[row + 1])
    ):
        return None
    return 1 if blanked[row + 1].startswith("=") else 2


def setext_rows(text: str) -> dict[int, int]:
    """Each setext heading's 0-based text row and its level. Code and metadata hold none: a key
    after a blank line in front matter sits over its closing `---`.
    """
    blanked = METADATA_BLOCK_RE.sub(
        lambda m: re.sub(r"[^\n]", " ", m.group(0)), citation_gate._blank_code(text)
    ).splitlines()
    return {row: level for row in range(len(blanked)) if (level := setext_level(blanked, row))}


_CLOSING_RE = re.compile(rf"{_CLOSING}[ \t]*$")


def plain_title(heading: str) -> str:
    """A heading's own words, folded, to compare two of them by."""
    return " ".join(_CLOSING_RE.sub("", heading.strip(), count=1).split()).casefold()


def heading_rows(lines: list[str]) -> list[int]:
    blanked = citation_gate._blank_code("".join(lines)).splitlines()
    return [
        row
        for row, line in enumerate(blanked)
        if _ANY_HEADING_RE.match(line.strip())
        or _HEADING_RE.match(line.strip())
        or setext_level(blanked, row)
    ]


def heading_text(line: str) -> str:
    return re.sub(r"^#+\s*", "", line.strip())


def own_heading(text: str) -> str | None:
    lines = text.splitlines(keepends=True)
    index = section_start(lines)
    return None if index is None else heading_text(lines[index])


def is_reference_title(heading: str) -> bool:
    """Whether a later run finds the section under this heading, or adds another."""
    return _TITLE_RE.fullmatch(heading.strip()) is not None


def has_section(text: str) -> bool:
    return section_start(text.splitlines(keepends=True)) is not None


def section_start(lines: list[str]) -> int | None:
    """A heading in a fenced code block doesn't count: callers replace or strip from here down,
    which would truncate a tutorial that shows one.
    """
    blanked = citation_gate._blank_code("".join(lines)).splitlines()
    for i, line in enumerate(blanked):
        if _HEADING_RE.match(line.strip()) or (
            setext_level(blanked, i) and _TITLE_RE.fullmatch(line.strip())
        ):
            return i
    return None


def section_end(lines: list[str], start: int) -> int:
    """Not "to end of file": that loses appendices after References. A small copy of
    `core/draft/dossier/_sections.py`'s extent, as this layer may not import the dossier.
    """
    blanked = citation_gate._blank_code("".join(lines)).splitlines()
    for i in range(start + 1, len(blanked)):
        if _ANY_HEADING_RE.match(blanked[i].strip()) or setext_level(blanked, i):
            return i
    return len(lines)
