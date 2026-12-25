"""A turn's events, kept for a page that attaches again. Adjacent text of one agent is one run,
replayed as one text event numbered as its last delta, so the page shows it as the deltas built it.
"""

from array import array
from bisect import bisect_right

FOLD = 1024


class _Run:
    def __init__(self, agent: str | None) -> None:
        self.agent = agent
        self._chunks: list[str] = []
        self._tail: list[str] = []
        self._seqs = array("q")
        self._ends = array("q")

    @property
    def seq(self) -> int:
        return self._seqs[-1]

    def add(self, event: dict) -> None:
        delta = event["delta"]
        self._tail.append(delta)
        self._seqs.append(event["seq"])
        self._ends.append((self._ends[-1] if self._ends else 0) + len(delta))
        if len(self._tail) >= FOLD:
            self._chunks.append("".join(self._tail))
            self._tail = []

    def event(self, after: int) -> dict:
        first = bisect_right(self._seqs, after)
        start = self._ends[first - 1] if first else 0
        text = "".join([*self._chunks, *self._tail])
        return {"kind": "text", "seq": self.seq, "agent": self.agent, "delta": text[start:]}


class EventBuffer:
    def __init__(self) -> None:
        self._held: list[dict | _Run] = []

    def add(self, event: dict) -> None:
        last = self._held[-1] if self._held else None
        if event["kind"] != "text":
            self._held.append(event)
            return
        if not isinstance(last, _Run) or last.agent != event["agent"]:
            last = _Run(event["agent"])
            self._held.append(last)
        last.add(event)

    def drop(self, kind: str, ident: str) -> None:
        self._held = [
            held
            for held in self._held
            if isinstance(held, _Run) or (held["kind"], held.get("id")) != (kind, ident)
        ]

    # What a page that applied every event up to `after` still lacks, other kinds as published.
    def after(self, after: int) -> list[dict]:
        found = []
        for held in self._held:
            if isinstance(held, _Run):
                if held.seq > after:
                    found.append(held.event(after))
            elif held["seq"] > after:
                found.append(held)
        return found
