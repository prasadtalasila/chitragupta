"""The `## ` sections of a dossier's `scope.md`, without what stands in a comment."""

from collections.abc import Collection
from typing import NamedTuple

from chitragupta.core.markup._prose_lines import fence
from chitragupta.core.markup.structure import COMMENT


class Section(NamedTuple):
    # Every row of the file without its line end; one inside a comment or a code block is blank.
    seen: list[str]
    # Its heading's row, and the row after its last.
    first: int
    end: int


# On each row that only goes on with a comment, while the comments are taken out.
_GOES_ON = "\0"


def described_rows(text: str) -> list[str | None]:
    """Each row without its line end and its comments; None for one a comment above goes on over."""
    text = COMMENT.sub(lambda m: f"\n{_GOES_ON}" * m.group(0).count("\n"), text)
    rows = [row.removesuffix("\r") for row in text.split("\n")]
    return [None if row == _GOES_ON else row.replace(_GOES_ON, "") for row in rows]


def _fenced(given: list[str]) -> tuple[list[str], int | None]:
    """The rows, blank in a code block, and the row where one opens that is not closed."""
    rows, mark, opened = [], None, 0
    for number, line in enumerate(given):
        was, mark = mark, fence(mark, line)
        if was is None:
            opened = number
        rows.append(line if was is None and mark is None else "")
    return rows, opened if mark else None


def _given(text: str) -> list[str]:
    return [(row or "").rstrip() for row in described_rows(text.removeprefix("\ufeff"))]


def _seen(text: str) -> tuple[list[str], int | None]:
    """A code block that is not closed ends at the next `## ` heading, so that it hides no section
    but its own. The first such block's row is given too.
    """
    given, seen, first = _given(text), [], None
    while True:
        rows, opened = _fenced(given[len(seen) :])
        if opened is None:
            return seen + rows, first
        opened += len(seen)
        first = opened if first is None else first
        after = (row for row in range(opened, len(given)) if given[row].startswith("## "))
        seen += rows[: next(after, len(given)) - len(seen)]


def left_open(text: str, heading: str) -> int | None:
    """The line, from 1, of a code block that is not closed and opens above the end of `heading`'s
    section, where Markdown would hide the heading or what is written under it.
    """
    opened, found = _seen(text)[1], section_rows(text, heading)
    if opened is None or f"## {heading}" not in _given(text):
        return None
    return opened + 1 if found is None or opened < found.end else None


def section_rows(text: str, heading: str) -> Section | None:
    seen = _seen(text)[0]
    first = next((row for row, line in enumerate(seen) if line == f"## {heading}"), None)
    if first is None:
        return None
    after = (row for row in range(first + 1, len(seen)) if seen[row].startswith("## "))
    return Section(seen, first, next(after, len(seen)))


def section_text(text: str, heading: str, without: Collection[int] = ()) -> str:
    """`""` when it is missing or unfilled. `without`: rows of the file to leave out."""
    found = section_rows(text, heading)
    if found is None:
        return ""
    rows = described_rows(text)
    kept = (rows[row] for row in range(found.first + 1, found.end) if row not in without)
    return "\n".join(row for row in kept if row is not None).strip()
