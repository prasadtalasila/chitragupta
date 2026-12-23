"""A webapp turn's authorship and `agent-run` snapshots: its start before the prompt is sent, its
end once the turn is over. Chained, so a fast next prompt's start never lands before the previous
turn's end.
"""

import asyncio
import logging
import uuid
from collections.abc import Callable, Coroutine
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft.authorship import joined
from chitragupta.core.draft.dossier._checkpoints import checkpoint
from chitragupta.webapp.agent.draft_binding import Run

log = logging.getLogger(__name__)


class TurnCheckpoints:
    def __init__(self, run: Run) -> None:
        self._run = run
        self._last: asyncio.Task | None = None
        self._turn = ""
        self._unnamed: str | None = None

    async def start(self, draft: str, harness: str, session: str | None) -> None:
        if self._last is not None:
            await self._last
        self._turn = uuid.uuid4().hex
        self._unnamed = None if session else draft
        await self._take(draft, "start", harness, session)

    def joined(self, session: str | None) -> None:
        """Claude names a new conversation's session only after its first prompt."""
        draft = self._unnamed
        if draft is None or not session:
            return
        self._unnamed = None
        self._chain(self._quietly(joined, draft, self._turn, session))

    def end(self, draft: str, harness: str, session: str | None) -> asyncio.Task:
        self._unnamed = None
        return self._chain(self._take(draft, "end", harness, session))

    def _chain(self, work: Coroutine[None, None, None]) -> asyncio.Task:
        previous = self._last

        async def after() -> None:
            if previous is not None:
                await previous
            await work

        self._last = asyncio.create_task(after())
        return self._last

    async def settled(self) -> None:
        if self._last is not None:
            await self._last

    async def _take(self, draft: str, phase: str, harness: str, session: str | None) -> None:
        await self._quietly(checkpoint, draft, phase, None, (harness, session or ""), self._turn)

    async def _quietly(self, fn: Callable[..., object], draft: str, *args: object) -> None:
        try:
            await self._run(fn, config.PROJECT_ROOT / Path(draft), *args)
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("an agent-run checkpoint failed (%s)", type(exc).__name__)
