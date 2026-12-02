"""Codex's spawned agents still running, as Claude Code's background
subagents are: a thread a `spawnAgent` call named, or whose turn started,
until its turn completes or it is no longer active. A rollback waits
while one runs, since its next write would race it."""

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

    def seen(self, method: str, params: Mapping, main: str | None) -> list[Background]:
        """A `Background` with every running child, when the set moved."""
        item, thread = params.get("item") or {}, params.get("threadId")
        if _spawned(method, item):
            named = {t for t in item.get("receiverThreadIds") or [] if isinstance(t, str)}
            return self._moved(self.running | (named - {main}))
        if not isinstance(thread, str) or thread == main:
            return []
        if method == "turn/started":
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
        return [Background(tuple(sorted(running)))]
