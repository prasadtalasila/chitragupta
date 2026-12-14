"""A webapp turn's `agent-run` snapshots: its start before the prompt is
sent, its end once the turn is over. Chained, so a fast next prompt's
start never lands before the previous turn's end."""

import asyncio
import logging
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft.dossier._checkpoints import checkpoint
from chitragupta.webapp.agent.draft_binding import Run

log = logging.getLogger(__name__)


class TurnCheckpoints:
    def __init__(self, run: Run) -> None:
        self._run = run
        self._last: asyncio.Task | None = None

    async def start(self, draft: str, harness: str, session: str | None) -> None:
        if self._last is not None:
            await self._last
        await self._take(draft, "start", harness, session)

    def end(self, draft: str, harness: str, session: str | None) -> asyncio.Task:
        previous = self._last

        async def after() -> None:
            if previous is not None:
                await previous
            await self._take(draft, "end", harness, session)

        self._last = asyncio.create_task(after())
        return self._last

    async def settled(self) -> None:
        if self._last is not None:
            await self._last

    async def _take(self, draft: str, phase: str, harness: str, session: str | None) -> None:
        where = (harness, session or "")
        try:
            await self._run(checkpoint, config.PROJECT_ROOT / Path(draft), phase, None, where)
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("an agent-run checkpoint failed (%s)", type(exc).__name__)
