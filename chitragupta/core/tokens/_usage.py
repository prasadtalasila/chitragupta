"""The cumulative usage of one session and the line reader every harness shares."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple, TypedDict


class Usage(TypedDict):
    fresh: int
    cache_read: int
    cache_write: int
    output: int
    reasoning: int | None
    cost_usd: float | None


class Reading(NamedTuple):
    usage: Usage
    model: str | None
    effort: str | None = None
    agent: str | None = None
    own: Usage | None = None
    # Every subagent's spend is in `usage`.
    subagents: bool = True


def text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def family(root: str, parents: dict[str, str]) -> set[str]:
    """`root` and every descendant; a parent link that loops or names nothing known ends there."""
    found = {root}
    while more := {name for name, parent in parents.items() if parent in found} - found:
        found |= more
    return found


def json_lines(path: Path) -> Iterator[dict]:
    """A line that is not a JSON object (a write in flight) is skipped."""
    with path.open(encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            if isinstance(row, dict):
                yield row
