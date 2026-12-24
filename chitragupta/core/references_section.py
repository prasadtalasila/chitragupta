"""Where a draft's References section starts and ends, for callers that need no ledger."""

import re

from chitragupta.core.draft import citation_gate


# The References heading, bare or numbered, at any heading level; multi-level, or a book's
# bibliography is scanned as prose.
# Shared with `core/review/_claims.py` and `style_typeset.py` so all three agree on which words
# open a bibliography. Every caller anchors it at both ends, as their actions are destructive. `[
# \t]`, not `\s`, so DOTALL cannot run a title onto the next line. A letter or Roman-numeral number
# needs its `.` or `)`.
REFERENCE_TITLE = (
    r"(?:(?:\d+(?:\.\d+)*[.)]?|(?:[A-Z]|[IVXLC]+)[.)])[ \t]*)?"
    r"(?:References|Bibliography|Works[ \t]+cited)"
)
_HEADING_RE = re.compile(rf"^#{{1,6}}[ \t]*{REFERENCE_TITLE}[ \t]*$", re.IGNORECASE)


_TITLE_RE = re.compile(rf"{REFERENCE_TITLE}", re.IGNORECASE)

# Any level: a heading nested under References still ends it.
_ANY_HEADING_RE = re.compile(r"^#{1,6}\s")

# The gate's setext underline: unindented, all `=` or all `-`.
_UNDERLINE_RE = re.compile(r"(?:=+|-+)[ \t]*$")


def _setext(blanked: list[str], row: int) -> bool:
    """Pandoc reads `row` as a setext heading's text only after a blank line, so a rule under a
    wrapped line is not one.
    """
    return (
        bool(blanked[row].strip())
        and (row == 0 or not blanked[row - 1].strip())
        and row + 1 < len(blanked)
        and bool(_UNDERLINE_RE.match(blanked[row + 1]))
    )


def has_section(text: str) -> bool:
    return section_start(text.splitlines(keepends=True)) is not None


def section_start(lines: list[str]) -> int | None:
    """A heading in a fenced code block doesn't count: callers replace or strip from here down,
    which would truncate a tutorial that shows one.
    """
    blanked = citation_gate._blank_code("".join(lines)).splitlines()
    for i, line in enumerate(blanked):
        if _HEADING_RE.match(line.strip()) or (
            _setext(blanked, i) and _TITLE_RE.fullmatch(line.strip())
        ):
            return i
    return None


def section_end(lines: list[str], start: int) -> int:
    """Not "to end of file": that loses appendices after References. A small copy of
    `core/draft/dossier/_sections.py`'s extent, as this layer may not import the dossier.
    """
    blanked = citation_gate._blank_code("".join(lines)).splitlines()
    for i in range(start + 1, len(blanked)):
        if _ANY_HEADING_RE.match(blanked[i].strip()) or _setext(blanked, i):
            return i
    return len(lines)
