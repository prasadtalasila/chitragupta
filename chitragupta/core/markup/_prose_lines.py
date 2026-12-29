"""The lines of a book's `spec.md` outside its fenced code, and what an open fence is while a carry
cuts a draft into blocks. A draft's headings are `structure.py`'s: a sign-off holds digests of what
this finds in the spec, so its reading may not change.
"""

import re
from collections.abc import Iterator

_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)", re.DOTALL)
_VERBATIM_BEGIN = re.compile(r"\\begin\{(verbatim|lstlisting|minted|Verbatim)\*?\}")
_VERBATIM_END = re.compile(r"\\end\{(verbatim|lstlisting|minted|Verbatim)\*?\}")


def _closes(row: str, mark: str) -> bool:
    found = _FENCE.fullmatch(row.rstrip())
    return bool(
        found
        and found.group(1)[0] == mark[0]
        and len(found.group(1)) >= len(mark)
        and not found.group(2)
    )


def fence(mark: str | None, line: str) -> str | None:
    """The open fence's run of backticks or tildes after `line`, or None outside one. A fence closes
    only on a bare run of its own character at least as long, so a shorter fence inside it is code.
    """
    row = line.strip()
    if mark is not None:
        return None if _closes(row, mark) else mark
    opener = _FENCE.fullmatch(row)
    return opener.group(1) if opener else None


def _prose_lines(lines: list[str]) -> Iterator[tuple[int, str]]:
    """(line number, line), outside fenced code blocks and LaTeX verbatim environments."""
    mark = None
    in_verbatim = False
    for number, line in enumerate(lines, 1):
        was, mark = mark, fence(mark, line)
        if was is not None or mark is not None:
            continue
        if _VERBATIM_BEGIN.search(line):
            in_verbatim = True
        if _VERBATIM_END.search(line):
            in_verbatim = False
            continue
        if not in_verbatim:
            yield number, line
