"""Codex's spawned agents still running: a thread a `spawnAgent` call named, or whose turn started,
until its turn completes or it is no longer active. A rollback waits while one runs, since its next
write would race it.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from chitragupta.webapp.agent.adapter import Background


def _spawned(method: str, item: Mapping) -> bool:
    return (
        method == "item/completed"
        and item.get("type") == "collabAgentToolCall"
        and item.get("tool") == "spawnAgent"
        and item.get("status") == "completed"
    )


@dataclass
class Children:
    running: frozenset[str] = field(default_factory=frozenset)
    _turns: dict[str, str] = field(default_factory=dict)

    def turns(self) -> list[tuple[str, str]]:
        return [(thread, turn) for thread, turn in self._turns.items() if thread in self.running]

    def seen(self, method: str, params: Mapping, main: str | None) -> list[Background]:
        item, thread = params.get("item") or {}, params.get("threadId")
        if _spawned(method, item):
            named = {t for t in item.get("receiverThreadIds") or [] if isinstance(t, str)}
            return self._moved(self.running | (named - {main}))
        if not isinstance(thread, str) or thread == main:
            return []
        if method == "turn/started":
            # Only a turn's start names it: a late item of an older turn must not replace it.
            turn = (params.get("turn") or {}).get("id")
            if isinstance(turn, str):
                self._turns[thread] = turn
            return self._moved(self.running | {thread})
        status = (params.get("status") or {}).get("type")
        ended = method == "turn/completed" or (
            method == "thread/status/changed" and status != "active"
        )
        return self._moved(self.running - {thread}) if ended else []

    def lost(self) -> list[Background]:
        return self._moved(frozenset())

    def _moved(self, running: frozenset[str]) -> list[Background]:
        if running == self.running:
            return []
        self.running = running
        self._turns = {thread: turn for thread, turn in self._turns.items() if thread in running}
        return [Background(tuple(sorted(running)))]
