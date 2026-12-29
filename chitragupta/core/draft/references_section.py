"""Where a draft's References section starts and ends, for callers that need no ledger.

Lines keep their own endings, and rows count from 0.
"""

import re

from chitragupta.core.markup import structure
from chitragupta.core.markup.structure import is_reference_title


def heading_rows(lines: list[str]) -> list[int]:
    text = "".join(lines)
    listed = {start for start, _ in structure.sections_titled(text, is_reference_title)}
    return sorted(listed | structure.markdown_rows(text).keys())


def heading_text(line: str) -> str:
    return re.sub(r"^#+\s*", "", line.strip())


def own_heading(text: str) -> str | None:
    lines = text.splitlines(keepends=True)
    index = section_start(lines)
    return None if index is None else heading_text(lines[index])


def has_section(text: str) -> bool:
    return section_start(text.splitlines(keepends=True)) is not None


def section_start(lines: list[str]) -> int | None:
    """A heading in a fenced code block doesn't count: callers replace or strip from here down,
    which would truncate a tutorial that shows one.
    """
    found = structure.references("".join(lines))
    return None if found is None else found[0]


def section_end(lines: list[str], start: int) -> int:
    """Not "to end of file": that loses appendices after References."""
    later = (row for row in structure.markdown_rows("".join(lines)) if row > start)
    return min(later, default=len(lines))
