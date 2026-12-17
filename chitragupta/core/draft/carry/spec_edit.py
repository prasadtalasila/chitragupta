"""The outline text with sections a carry brought into a chapter declared in
it. The outline changes, so the chapter's approval no longer holds: a person
signs it again, never the carry."""

import re
from pathlib import Path

from chitragupta.core.draft import spec
from chitragupta.core.draft.dossier._sections import _prose_lines
from chitragupta.core.draft.spec._align import _NUMBERING

_NOT_ID = re.compile(r"[^a-z0-9]+")
CHAPTER_LEVEL = 3


def slug(title: str, taken: set[str]) -> str:
    base = "sec-" + (_NOT_ID.sub("-", title.lower()).strip("-") or "section")
    found, number = base, 2
    while found in taken:
        found, number = f"{base}-{number}", number + 1
    return found


def _end_of(text: str, chapter: str) -> int | None:
    """The line index after the last line of `chapter`'s block, or None if no
    chapter carries `chapter` as its id."""
    lines = text.splitlines()
    start = None
    for number, line in _prose_lines(lines):
        found = spec._HEADING.match(line)
        if found is None:
            continue
        if start is not None and len(found.group(1)) <= CHAPTER_LEVEL:
            return _trimmed(lines, number - 1)
        if found.group(3) == chapter and len(found.group(1)) == CHAPTER_LEVEL:
            start = number
    return None if start is None else _trimmed(lines, len(lines))


def _trimmed(lines: list[str], end: int) -> int:
    while end > 0 and not lines[end - 1].strip():
        end -= 1
    return end


def declared(text: str, chapter: str, titles: list[str], source: str) -> str:
    at = _end_of(text, chapter)
    if at is None or not titles:
        return text
    taken = {entry["id"] for entry in spec.parse(text)["units"]}
    added = []
    for numbered in titles:
        title = _NUMBERING.sub("", numbered)
        found = slug(title, taken)
        taken.add(found)
        added += ["", f"#### {title} {{#{found}}}", "", f"Carried in from {source}."]
    lines = text.splitlines()
    return "\n".join([*lines[:at], *added, *lines[at:]]) + "\n"
