"""Attribute each session's cumulative log lines to drafts: a mark takes what came before it."""

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.tokens._usage import text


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


@dataclass
class _Walk:
    prev_input: int = 0
    prev_output: int = 0
    prev_cost: float = 0.0
    irregular: bool = False
    chunks: list[Chunk] = field(default_factory=list)


def _number(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(value)
    return value


TEXT_FIELDS = ("model", "draft", "skill")


def text_fields_ok(row: dict) -> bool:
    return all(isinstance(row.get(name), (str, type(None))) for name in TEXT_FIELDS)


def _entry(row: dict) -> Entry:
    if not text_fields_ok(row):
        raise ValueError(row)
    usage = row["usage"]
    cost = usage.get("cost_usd")
    return Entry(
        ts=str(row["ts"]),
        kind=str(row["kind"]),
        harness=str(row["harness"]),
        session=str(row["session"]),
        model=row.get("model"),
        effort=text(row.get("effort")),
        draft=row.get("draft"),
        skill=row.get("skill"),
        input=sum(_number(usage[name]) for name in ("fresh", "cache_read", "cache_write")),
        output=_number(usage["output"]),
        cost=float(cost) if isinstance(cost, (int, float)) else None,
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


def _step(walk: _Walk, entry: Entry) -> tuple[int, int, float | None]:
    delta_in, delta_out = entry.input - walk.prev_input, entry.output - walk.prev_output
    if delta_in < 0 or delta_out < 0:
        walk.irregular = True
    walk.prev_input, walk.prev_output = entry.input, entry.output
    delta_cost = None
    if entry.cost is not None:
        delta_cost = entry.cost - walk.prev_cost
        walk.prev_cost = entry.cost
        walk.irregular = walk.irregular or delta_cost < 0
    return max(delta_in, 0), max(delta_out, 0), None if delta_cost is None else max(delta_cost, 0)


def _add(chunk: Chunk, delta: tuple[int, int, float | None]) -> None:
    chunk.input += delta[0]
    chunk.output += delta[1]
    if delta[2] is not None:
        chunk.cost = (chunk.cost or 0.0) + delta[2]


def _session(entries: list[Entry]) -> list[Chunk]:
    walk = _Walk()
    pending = Chunk(entries[0].harness, entries[0].session, None, None, "", None, None)
    for entry in entries:
        walk.irregular = False
        _add(pending, _step(walk, entry))
        pending.irregular = pending.irregular or walk.irregular
        if entry.kind == "mark":
            pending.draft, pending.skill = entry.draft, entry.skill
            walk.chunks.append(pending)
            pending = Chunk(entry.harness, entry.session, None, None, "", None, None)
    if walk.chunks:
        _add(walk.chunks[-1], (pending.input, pending.output, pending.cost))
        walk.chunks[-1].irregular = walk.chunks[-1].irregular or pending.irregular
    else:
        walk.chunks.append(pending)
    for chunk in walk.chunks:
        chunk.model, chunk.effort = entries[-1].model, entries[-1].effort
        chunk.ended = entries[-1].ts
    walk.chunks[-1].lower_bound = entries[-1].kind == "mark"
    return walk.chunks


def attribute(entries: list[Entry]) -> Iterator[Chunk]:
    by_session: dict[tuple[str, str], list[Entry]] = {}
    for entry in sorted(entries, key=lambda each: each.ts):
        by_session.setdefault((entry.harness, entry.session), []).append(entry)
    for lines in by_session.values():
        yield from _session(lines)
