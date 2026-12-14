"""The exact edit a style finding's fix makes, built once in the core:
the CLI applies it to the file and the webapp splices it into its buffer
(#1479). No edit may touch a citation, so a fix can never change what the
gate checks.

A replacement keeps the match's initial capital. A removal eats one
adjacent space and capitalises the next word on the line when the match
began a sentence, which it does after a sentence end, a heading line or
the start of the draft.
"""

import re
from typing import TypedDict

from chitragupta.core.draft import _pandoc_cites, citation_gate

_BRACKETED = re.compile(r"\[[^\[\]]*@[^\[\]]*\]")
_NOT_A_SENTENCE_START = re.compile(r"[\w,;]$")
_HEADING = re.compile(r"\s{0,3}#{1,6}\s|\s*\\(?:part|chapter|(?:sub)*section|paragraph)\*?[\[{]")


class FixEdit(TypedDict):
    """Replace columns `column` to `end_column` of `line` with `text`: one
    line, 1-based, inclusive, in code points as Vale's span, and never
    empty (`end_column` >= `column`). `label` names the choice."""

    label: str
    line: int
    column: int
    end_column: int
    text: str


def citation_spans(text: str) -> list[tuple[int, int]]:
    spans = [(start, end) for start, end, _ in _pandoc_cites.citations(text)]
    spans += [match.span() for match in _BRACKETED.finditer(text)]
    return spans + [m.span() for m in citation_gate._LATEX_CITE_RE.finditer(text)]  # pylint: disable=protected-access


def overlaps(spans: list[tuple[int, int]], start: int, end: int) -> bool:
    return any(start < high and low < end for low, high in spans)


def line_start(lines: list[str], line: int) -> int:
    return sum(len(row) + 1 for row in lines[: line - 1])


def _began(lines: list[str], line: int, start: int, match: str) -> bool:
    if not match[:1].isupper():
        return False
    before, row = lines[line - 1][:start].rstrip(), line - 1
    while not before and row > 0:
        row -= 1
        before = lines[row].rstrip()
    heading = row < line - 1 and bool(_HEADING.match(before))
    return heading or not _NOT_A_SENTENCE_START.search(before)


def _removal(lines: list[str], line: int, start: int, end: int, match: str) -> FixEdit:
    row = lines[line - 1]
    began = _began(lines, line, start, match)
    if row[end : end + 1] == " ":
        end += 1
    elif start and row[start - 1] == " ":
        start -= 1
    text, at = "", end
    while at < len(row) and row[at] in " \t":
        at += 1
    if began and at < len(row) and row[at].upper() != row[at]:
        text, end = row[end:at] + row[at].upper(), at + 1
    return FixEdit(
        label=f"Delete “{match}”", line=line, column=start + 1, end_column=end, text=text
    )


def edit_for(
    lines: list[str], line: int, column: int, end_column: int, match: str, replacement: str | None
) -> FixEdit:
    """The edit replacing `match` at its span, or removing it when
    `replacement` is None."""
    start, end = column - 1, end_column
    if replacement is None:
        return _removal(lines, line, start, end, match)
    text = replacement[:1].upper() + replacement[1:] if match[:1].isupper() else replacement
    label = f"Replace with “{replacement}”"
    return FixEdit(label=label, line=line, column=column, end_column=end_column, text=text)


def applied(text: str, edits: list[FixEdit]) -> str:
    """`text` with every edit made, last first, so each range still holds."""
    for edit in sorted(edits, key=lambda e: (e["line"], e["column"]), reverse=True):
        start = line_start(text.split("\n"), edit["line"])
        text = (
            text[: start + edit["column"] - 1] + edit["text"] + text[start + edit["end_column"] :]
        )
    return text
