"""The learning objectives that nothing in a textbook chapter's skeleton serves."""

import re
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier._points import NUMBER, Parsed
from chitragupta.core.draft.dossier._points_text import Lines, normal
from chitragupta.core.draft.dossier._sections import Section, sections
from chitragupta.core.wording import one_line

_OBJECTIVES = re.compile(rf"^{NUMBER}Learning Objectives$", re.IGNORECASE)
_BEFORE = re.compile(rf"^{NUMBER}Before You Start$", re.IGNORECASE)
_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)]|\\item)\s+(\S.*)$")

_NAMED = re.compile(r"\bobjectives?\s+(\d+(?:(?:\s*(?:,|&|and|to|-|–))+\s*\d+)*)", re.IGNORECASE)
_RANGE = re.compile(r"(\d+)\s*(?:to|-|–)\s*(\d+)")


class ObjectiveEntry(TypedDict):
    number: int
    text: str
    line: int


def _lists(lines: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
    """Each list's top-level items with their lines: an item inside an item is part of it."""
    found: list[list[tuple[int, str]]] = []
    inside, numbered, indent = False, False, 0
    blank = True
    for number, line in lines:
        item = _ITEM.match(line)
        if item:
            digit, start = item[2][0].isdigit(), len(item[1])
            if not inside or (start <= indent and digit != numbered):
                found.append([])
                inside, numbered, indent = True, digit, start
            if start <= indent:
                found[-1].append((number, one_line(item[3])))
        elif line.lstrip().startswith("\\end{") or (
            blank and line.strip() and line == line.lstrip()
        ):
            inside = False
        blank = not line.strip()
    return found


def _under(
    title: re.Pattern[str], headings: list[Section], held: Lines
) -> list[tuple[int, str]] | None:
    at = next((n for n, one in enumerate(headings) if title.match(one.title)), None)
    if at is None:
        return None
    after = (one.start for one in headings[at + 1 :] if one.level <= headings[at].level)
    lines = range(headings[at].start + 1, next(after, len(held.raw) + 1))
    return [(number, held.raw[number - 1]) for number in lines if number not in held.inert]


def objectives(draft: Path, text: str) -> list[tuple[int, str]]:
    """Each with its line, in order: the list items under a Learning Objectives heading, or, with no
    such heading, those of the last list of Before You Start, since a Background may hold others.
    """
    text = normal(text)
    latex = citation_gate.is_latex(draft)
    held, headings = Lines(text, latex), sections(text, latex=latex)
    named = _under(_OBJECTIVES, headings, held)
    if named is not None:
        return [item for items in _lists(named) for item in items]
    lists = _lists(_under(_BEFORE, headings, held) or [])
    return lists[-1] if lists else []


def _numbers(text: str) -> set[int]:
    found: set[int] = set()
    for named in _NAMED.findall(text):
        found |= {int(one) for one in re.findall(r"\d+", named)}
        for first, last in _RANGE.findall(named):
            found |= set(range(int(first), min(int(last), 99) + 1))
    return found


def unserved(objectives: list[tuple[int, str]], parsed: Parsed) -> list[ObjectiveEntry]:
    """An objective is served by a section's `Serves` line or an exercise that names its number."""
    named: set[int] = set()
    for entry in parsed.entries:
        if entry.kind in ("serves", "exercise"):
            named |= _numbers(f"{entry.text} {entry.support}")
    return [
        ObjectiveEntry(number=number, text=text, line=line)
        for number, (line, text) in enumerate(objectives, 1)
        if number not in named
    ]
