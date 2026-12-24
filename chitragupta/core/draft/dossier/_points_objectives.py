"""The learning objectives that nothing in a textbook chapter's skeleton serves."""

import re
from typing import TypedDict

from chitragupta.core.draft.dossier._points import Parsed

_NAMED = re.compile(r"\bobjectives?\s+(\d+(?:(?:\s*(?:,|&|and|to|-|–))+\s*\d+)*)", re.IGNORECASE)
_RANGE = re.compile(r"(\d+)\s*(?:to|-|–)\s*(\d+)")


class ObjectiveEntry(TypedDict):
    number: int
    text: str
    line: int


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
