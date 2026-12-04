"""A job's recent lines, held for a reader that attaches late, and the SSE
form of each (#1271, plan D)."""

import asyncio
import bisect
import json
from collections import deque
from dataclasses import dataclass

from chitragupta.webapp._jobs_events import RunnerEvent

# The page draws only the latest of these, so only the last few are held.
PER_DOCUMENT = frozenset({"progress", "parsed", "embed_reached", "embed_done"})
TERMINAL = frozenset({"result", "refusal", "interrupted", "error"})
PINNED = TERMINAL | {"start"}

KEPT_LINES = 4000
KEPT_BYTES = 4 * 1024 * 1024
KEPT_DOCUMENTS = 200
# A reader this far behind is cut off; it reconnects with `after`.
SLOW = 1000


@dataclass(frozen=True)
class Line:
    n: int
    kind: str
    # As the child wrote it, never re-serialised.
    text: str

    def encoded(self) -> bytes:
        return f"id: {self.n}\nevent: {self.kind}\ndata: {self.text}\n\n".encode("utf-8")


def encode(event: RunnerEvent) -> bytes:
    data = json.dumps(event, separators=(",", ":"))
    return f"event: {event['kind']}\ndata: {data}\n\n".encode("ascii")


class Buffer:
    def __init__(self, lines: int = KEPT_LINES, size: int = KEPT_BYTES) -> None:
        self._limits = (lines, size)
        self._pinned: list[Line] = []
        self._general: deque[Line] = deque()
        self._size = 0
        self._documents: deque[Line] = deque(maxlen=KEPT_DOCUMENTS)
        self._dropped: list[int] = []

    def add(self, line: Line) -> None:
        if line.kind in PINNED:
            self._pinned.append(line)
        elif line.kind in PER_DOCUMENT:
            self._documents.append(line)
        else:
            self._general.append(line)
            self._size += len(line.text)
            while len(self._general) > self._limits[0] or self._size > self._limits[1]:
                dropped = self._general.popleft()
                self._size -= len(dropped.text)
                self._dropped.append(dropped.n)

    def after(self, n: int) -> tuple[int, list[Line]]:
        """How many lines above `n` that a reader needs are no longer held,
        and every held line above `n`, in order. A dropped per-document
        line is not missed: a later one replaces it."""
        held = [line for line in (*self._pinned, *self._general, *self._documents) if line.n > n]
        missed = len(self._dropped) - bisect.bisect_right(self._dropped, n)
        return missed, sorted(held, key=lambda line: line.n)


class Reader:
    """One stream's queue; the child never waits on it."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._loaded = 0
        self.cut = False

    def load(self, data: bytes) -> None:
        """A replayed line, which does not count against the reader's lag."""
        self._loaded += 1
        self._queue.put_nowait(data)

    def put(self, data: bytes) -> None:
        if self.cut:
            return
        if self._queue.qsize() >= self._loaded + SLOW:
            self.close(encode({"kind": "closed", "why": "slow"}))
            return
        self._queue.put_nowait(data)

    def close(self, last: bytes) -> None:
        if self.cut:
            return
        self.cut = True
        self._queue.put_nowait(last)
        self._queue.put_nowait(None)

    async def get(self) -> bytes | None:
        return await self._queue.get()
