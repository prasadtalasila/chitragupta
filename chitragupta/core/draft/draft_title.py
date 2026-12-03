"""A draft's title as the webapp names it: its first heading, else its file stem."""

import re
from itertools import islice
from pathlib import Path

from chitragupta.core.draft.citation_gate import is_latex

HEAD_LINES = 200

_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")
_ATX_H1 = re.compile(r" {0,3}#[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")
_COMMENT = re.compile(r"(?<!\\)%.*$", re.MULTILINE)
_SECTIONING = re.compile(r"\\(?:chapter|section)\*?\s*(?:\[[^\]]*\]\s*)?\{")


def _head(path: Path) -> list[str]:
    with path.open(encoding="utf-8", errors="replace") as handle:
        return [line.rstrip("\r\n") for line in islice(handle, HEAD_LINES)]


def _after_front_matter(lines: list[str]) -> list[str]:
    if not lines or lines[0].strip() != "---":
        return lines
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() in ("---", "..."):
            return lines[index + 1 :]
    return []


def _markdown_title(lines: list[str]) -> str | None:
    fence = None
    for line in _after_front_matter(lines):
        opened = _FENCE.match(line)
        if fence is not None:
            if opened and opened.group(1)[0] == fence[0] and len(opened.group(1)) >= len(fence):
                fence = None
            continue
        if opened:
            fence = opened.group(1)
            continue
        heading = _ATX_H1.match(line)
        if heading and heading.group(1).strip():
            return heading.group(1).strip()
    return None


def _latex_title(lines: list[str]) -> str | None:
    text = _COMMENT.sub("", "\n".join(lines))
    found = _SECTIONING.search(text)
    if found is None:
        return None
    depth, start = 1, found.end()
    for index in range(start, len(text)):
        if text[index] == "{" and text[index - 1] != "\\":
            depth += 1
        elif text[index] == "}" and text[index - 1] != "\\":
            depth -= 1
            if depth == 0:
                return text[start:index].strip() or None
    return None


def draft_title(path: Path) -> str:
    lines = _head(path)
    title = _latex_title(lines) if is_latex(path) else _markdown_title(lines)
    return title or path.stem
