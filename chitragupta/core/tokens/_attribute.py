"""The token log's lines as entries, and the chunks a session's walk cuts them into."""

import json
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.tokens._usage import text

Spend = tuple[int, int, float | None]


@dataclass
class Entry:
    ts: str
    kind: str
    harness: str
    session: str
    model: str | None
    effort: str | None
    draft: str | None
    skill: str | None
    input: int
    output: int
    cost: float | None
    agent: str | None = None
    own: Spend | None = None
    subagents: bool = True


@dataclass
class Chunk:
    harness: str
    session: str
    model: str | None
    effort: str | None
    ended: str
    draft: str | None
    skill: str | None
    input: int = 0
    output: int = 0
    cost: float | None = None
    lower_bound: bool = False
    irregular: bool = False
    includes_earlier: bool = False
    subagents: bool = True


def _number(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(value)
    return value


TEXT_FIELDS = ("model", "draft", "skill", "agent")


def text_fields_ok(row: dict) -> bool:
    return all(isinstance(row.get(name), (str, type(None))) for name in TEXT_FIELDS)


def _spend(usage: dict) -> Spend:
    cost = usage.get("cost_usd")
    return (
        sum(_number(usage[name]) for name in ("fresh", "cache_read", "cache_write")),
        _number(usage["output"]),
        float(cost) if isinstance(cost, (int, float)) else None,
    )


def _own(row: dict) -> Spend | None:
    """A line without both `agent` and `own` is session-wide, as every line before them was."""
    own = row.get("own")
    if own is not None and not isinstance(own, dict):
        raise ValueError(own)
    return _spend(own) if own is not None and row.get("agent") is not None else None


def _entry(row: dict) -> Entry:
    if not text_fields_ok(row):
        raise ValueError(row)
    spent_in, spent_out, cost = _spend(row["usage"])
    return Entry(
        ts=str(row["ts"]),
        kind=str(row["kind"]),
        harness=str(row["harness"]),
        session=str(row["session"]),
        model=row.get("model"),
        effort=text(row.get("effort")),
        draft=row.get("draft"),
        skill=row.get("skill"),
        input=spent_in,
        output=spent_out,
        cost=cost,
        agent=row.get("agent"),
        own=_own(row),
        subagents=row.get("subagents", row["harness"] != "codex") is True,
    )


def read(path: Path) -> tuple[list[Entry], int]:
    found: list[Entry] = []
    skipped = 0
    if not path.is_file():
        return found, skipped
    with path.open(encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            if not raw.strip():
                continue
            try:
                found.append(_entry(json.loads(raw)))
            except (ValueError, KeyError, TypeError, AttributeError):
                skipped += 1
    return found, skipped
