"""A draft's title: its first heading, else its file stem."""

import re
from itertools import islice
from pathlib import Path

from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.markup import structure

HEAD_LINES = 200

# Two readings of its own, both on the words alone: a `#` with no space before it is part of the
# title, and only the first command is asked for.
_CLOSING = re.compile(r"(?:[ \t]+#+)?[ \t]*$")
_COMMENT = re.compile(r"(?<!\\)%.*$", re.MULTILINE)
# All that can hide a `#` line further down: a code span or fence, a comment, a raw block, metadata
# and an environment. A line with none of them leaves the ones below it as they look.
_MAY_HIDE = ("`", "~~~", "<", "---", "\\begin")
_MAY_HIDE_TEX = re.compile(r"\\begin\{(?:verbatim|lstlisting|minted|Verbatim|comment)\*?\}")
_TEX_COMMAND = re.compile(r"\\(?:chapter|section)(?![A-Za-z])")


def _front_matter(lines: list[str]) -> int:
    """How many lines it takes: all of them when it is never closed."""
    if not lines or lines[0].strip() != "---":
        return 0
    ends = (index for index, line in enumerate(lines[1:], 2) if line.strip() in ("---", "..."))
    return next(ends, len(lines))


def _title(heading: structure.Heading) -> str:
    return _CLOSING.sub("", heading.text, count=1).strip()


def _markdown_title(text: str) -> str | None:
    above = _front_matter(text.split("\n"))
    for each in structure.read(text):
        if each.kind == "hash" and each.level == 1 and above < each.line <= HEAD_LINES:
            if title := _title(each):
                return title
    return None


def _first_command(text: str, shown: str) -> structure.Heading | None:
    commands = structure.tex_headings(text, shown)
    return next((each for each in commands if each.command in ("chapter", "section")), None)


def _words(first: structure.Heading | None) -> str | None:
    if first is None or not first.closed or first.last > HEAD_LINES:
        return None
    return _COMMENT.sub("", first.text).strip() or None


def _latex_title(text: str) -> str | None:
    return _words(_first_command(text, structure.tex_shown(text)))


class _Unsettled(Exception):
    """The head alone does not say: something in it may hide a heading, or be closed below it."""


def _markdown_head(head: list[str]) -> str | None:
    for line in head:
        if len(line.splitlines()) > 1:
            raise _Unsettled
        if line.startswith("#"):
            found = structure.read(line)
            if found and found[0].level == 1 and (title := _title(found[0])):
                return title
        if any(mark in line for mark in _MAY_HIDE):
            raise _Unsettled
    return None


def _latex_head(head: list[str]) -> str | None:
    text = "".join(head)
    shown = structure.tex_shown(text)
    seen, first = _TEX_COMMAND.search(shown), _first_command(text, shown)
    if seen and not (first and first.closed and first.at == seen.start()):
        raise _Unsettled
    if (hides := _MAY_HIDE_TEX.search(text)) and not (first and first.end < hides.start()):
        raise _Unsettled
    return _words(first)


def draft_title(path: Path) -> str:
    """From the first lines alone where they settle it: a draft tree asks for every draft's."""
    latex = is_latex(path)
    with path.open(encoding="utf-8", errors="replace") as handle:
        head = list(islice(handle, HEAD_LINES))
        try:
            title = _latex_head(head) if latex else _markdown_head(head)
        except _Unsettled:
            text = "".join(head) + handle.read()
            title = _latex_title(text) if latex else _markdown_title(text)
    return title or path.stem
