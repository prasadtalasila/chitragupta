"""Walk each session's running totals in time order and cut them into chunks, one per draft or none.

A subagent's mark is charged from its own total, and the same amount comes out of the session's own
chunks, latest first, so nothing is counted twice.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field

from chitragupta.core.tokens._attribute import Chunk, Entry, Spend

NOTHING: Spend = (0, 0, None)


def _minus(now: Spend, then: Spend) -> tuple[Spend, bool]:
    spent_in, spent_out = now[0] - then[0], now[1] - then[1]
    cost = None if now[2] is None else now[2] - (then[2] or 0.0)
    fell = spent_in < 0 or spent_out < 0 or (cost is not None and cost < 0)
    return (max(spent_in, 0), max(spent_out, 0), None if cost is None else max(cost, 0.0)), fell


def _add(chunk: Chunk, spend: Spend) -> None:
    chunk.input += spend[0]
    chunk.output += spend[1]
    if spend[2] is not None:
        chunk.cost = (chunk.cost or 0.0) + spend[2]


def _take(chunk: Chunk, spend: Spend) -> Spend:
    """Takes `spend` out of `chunk`, never below zero, and returns what it could not take."""
    took_in, took_out = min(chunk.input, spend[0]), min(chunk.output, spend[1])
    chunk.input, chunk.output = chunk.input - took_in, chunk.output - took_out
    left = spend[2]
    if spend[2] is not None and chunk.cost is not None:
        took = min(chunk.cost, spend[2])
        chunk.cost, left = chunk.cost - took, spend[2] - took
    return spend[0] - took_in, spend[1] - took_out, left


def _spent(chunk: Chunk) -> bool:
    return bool(chunk.input or chunk.output or chunk.cost)


@dataclass
class _Walk:
    first: Entry
    last_mark: int
    prev: Spend = NOTHING
    opened: str = "session"
    tail: Chunk | None = None
    chunks: list[Chunk] = field(default_factory=list)
    closed: list[tuple[int, Chunk]] = field(default_factory=list)
    agents: dict[str, tuple[int, Spend]] = field(default_factory=dict)
    pending: Chunk = field(init=False)

    def __post_init__(self) -> None:
        self.pending = self._fresh()

    def _fresh(self) -> Chunk:
        return Chunk(self.first.harness, self.first.session, None, None, "", None, None)

    def step(self, index: int, entry: Entry) -> None:
        spent, fell = _minus((entry.input, entry.output, entry.cost), self.prev)
        self.prev = (entry.input, entry.output, self.prev[2] if entry.cost is None else entry.cost)
        _add(self.pending, spent)
        self.pending.irregular = self.pending.irregular or fell
        if entry.agent is not None and entry.own is not None:
            self._agent(index, entry, (entry.agent, entry.own))
        elif entry.kind in ("mark", "start"):
            self._close(index, entry if entry.kind == "mark" else None)
        elif self.tail is not None:
            self._settle(self.tail, entry.subagents)

    def _close(self, index: int, mark: Entry | None) -> None:
        """A mark takes the open interval; a start leaves it to no draft."""
        chunk, self.pending = self.pending, self._fresh()
        if mark is not None:
            chunk.draft, chunk.skill = mark.draft, mark.skill
            chunk.includes_earlier = self.opened == "session"
            chunk.subagents = mark.subagents
        if mark is not None or _spent(chunk):
            self.chunks.append(chunk)
            self.closed.append((index, chunk))
        if mark is None and self.tail is not None and _spent(chunk):
            self.tail.lower_bound = True
        self.opened = "start" if mark is None else "mark"
        self.tail = chunk if mark is not None and index == self.last_mark else None

    def _settle(self, tail: Chunk, subagents: bool) -> None:
        """After the session's last mark, its draft keeps what came up to the next turn's end."""
        self.tail = None
        _add(tail, (self.pending.input, self.pending.output, self.pending.cost))
        tail.irregular = tail.irregular or self.pending.irregular
        tail.subagents = tail.subagents and subagents
        self.pending = self._fresh()

    def _agent(self, index: int, entry: Entry, scope: tuple[str, Spend]) -> None:
        since, before = self.agents.get(scope[0], (-1, NOTHING))
        own, fell = _minus(scope[1], before)
        self.agents[scope[0]] = (index, scope[1])
        if entry.kind != "mark":
            return
        chunk = self._fresh()
        chunk.draft, chunk.skill, chunk.lower_bound, chunk.irregular = (
            entry.draft,
            entry.skill,
            True,
            fell,
        )
        chunk.subagents = entry.subagents
        _add(chunk, own)
        self.chunks.append(chunk)
        left = _take(self.pending, own)
        for closed_at, earlier in reversed(self.closed):
            if closed_at <= since:
                break
            left = _take(earlier, left)

    def finish(self, last: Entry) -> list[Chunk]:
        tail = self.tail
        if tail is not None:
            self._settle(tail, last.subagents)
            tail.lower_bound = True
        elif _spent(self.pending) or not self.chunks:
            self.chunks.append(self.pending)
        for chunk in self.chunks:
            chunk.model, chunk.effort, chunk.ended = last.model, last.effort, last.ts
        return self.chunks


def walk(entries: list[Entry]) -> list[Chunk]:
    marks = [i for i, entry in enumerate(entries) if entry.kind == "mark" and entry.own is None]
    state = _Walk(entries[0], marks[-1] if marks else -1)
    for index, entry in enumerate(entries):
        state.step(index, entry)
    return state.finish(entries[-1])


def attribute(entries: list[Entry]) -> Iterator[Chunk]:
    by_session: dict[tuple[str, str], list[Entry]] = {}
    for entry in sorted(entries, key=lambda each: each.ts):
        by_session.setdefault((entry.harness, entry.session), []).append(entry)
    for lines in by_session.values():
        yield from walk(lines)
