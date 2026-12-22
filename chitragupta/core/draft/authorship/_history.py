"""The journal as a graph: every person's file read together.

Order comes from the links between entries, never from a file, a line or a
clock, so every machine that holds the same entries reads the same history.
"""

from heapq import heapify, heappop, heappush
from typing import Any

Entry = dict[str, Any]


class Broken(ValueError):
    """Entries that do not form a history; `missing` is an id nothing holds."""

    def __init__(self, missing: str | None = None) -> None:
        super().__init__(missing)
        self.missing = missing


def _place(entry: Entry) -> tuple[str, str]:
    return str(entry.get("at", "")), entry["id"]


def _followers(known: dict[str, Entry]) -> tuple[dict[str, list[str]], dict[str, int]]:
    """Who follows each entry, and how many entries each one waits for."""
    after: dict[str, list[str]] = {name: [] for name in known}
    waits: dict[str, int] = {}
    for name, entry in known.items():
        before = set(entry["prev"])
        for one in before:
            if one not in known:
                raise Broken(one)
            after[one].append(name)
        waits[name] = len(before)
    return after, waits


def ordered(entries: list[Entry]) -> list[Entry]:
    """Each entry once, after all it follows; ties by time, then id."""
    known: dict[str, Entry] = {}
    for entry in entries:
        known.setdefault(entry["id"], entry)
    after, waits = _followers(known)
    ready = [_place(known[name]) for name, count in waits.items() if not count]
    heapify(ready)
    found: list[Entry] = []
    while ready:
        _, name = heappop(ready)
        found.append(known[name])
        for one in after[name]:
            waits[one] -= 1
            if not waits[one]:
                heappush(ready, _place(known[one]))
    if len(found) != len(known):
        raise Broken
    return found


def heads(entries: list[Entry]) -> list[str]:
    """The entries no other follows, by time, then id."""
    followed = {name for entry in entries for name in entry["prev"]}
    ends = sorted(_place(entry) for entry in entries if entry["id"] not in followed)
    return [name for _, name in ends]
