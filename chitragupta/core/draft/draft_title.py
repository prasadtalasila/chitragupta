"""A draft's title: its first heading, else its file stem."""

import re
from pathlib import Path

from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.markup import structure

HEAD_LINES = 200

# Two readings of its own, both on the words alone: a `#` with no space before it is part of the
# title, and only the first command is asked for.
_CLOSING = re.compile(r"(?:[ \t]+#+)?[ \t]*$")
_COMMENT = re.compile(r"(?<!\\)%.*$", re.MULTILINE)


def _front_matter(lines: list[str]) -> int:
    """How many lines it takes: all of them when it is never closed."""
    if not lines or lines[0].strip() != "---":
        return 0
    ends = (index for index, line in enumerate(lines[1:], 2) if line.strip() in ("---", "..."))
    return next(ends, len(lines))


def _markdown_title(text: str) -> str | None:
    above = _front_matter(text.split("\n"))
    for each in structure.read(text):
        if each.kind == "hash" and each.level == 1 and above < each.line <= HEAD_LINES:
            if title := _CLOSING.sub("", each.text, count=1).strip():
                return title
    return None


def _latex_title(text: str) -> str | None:
    commands = structure.tex_headings(text, structure.tex_shown(text))
    first = next((each for each in commands if each.command in ("chapter", "section")), None)
    if first is None or not first.closed or first.last > HEAD_LINES:
        return None
    return _COMMENT.sub("", first.text).strip() or None


def draft_title(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    title = _latex_title(text) if is_latex(path) else _markdown_title(text)
    return title or path.stem
