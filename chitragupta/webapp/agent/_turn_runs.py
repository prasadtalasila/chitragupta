"""A webapp turn's run in the authorship journal: its start before the prompt is sent, its
end once the turn is over. Chained, so a fast next prompt's start never lands before the previous
turn's end.
"""

import asyncio
import logging
import uuid
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

from chitragupta.core import config
from chitragupta.core.draft.authorship import joined, run_now
from chitragupta.core.draft.dossier._runs import mark_run
from chitragupta.webapp.agent.draft_binding import Run

log = logging.getLogger(__name__)


class TurnRuns:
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
        await self._mark(draft, "start", harness, session)

    def joined(self, session: str | None) -> None:
        """Claude names a new conversation's session only after its first prompt."""
        draft = self._unnamed
        if draft is None or not session:
            return
        self._unnamed = None
        self._chain(self._quietly(joined, draft, self._turn, session))

    def end(self, draft: str, harness: str, session: str | None) -> asyncio.Task:
        self._unnamed = None
        return self._chain(self._mark(draft, "end", harness, session))

    def now(self, draft: str, harness: str, session: str | None) -> asyncio.Task:
        """The journal's name for the run, or None. Call it before `end`, which closes the run."""
        return self._chain(self._quietly(run_now, draft, (harness, session or "")))

    def _chain(self, work: Coroutine[None, None, Any]) -> asyncio.Task:
        previous = self._last

        async def after() -> Any:
            if previous is not None:
                await previous
            return await work

        self._last = asyncio.create_task(after())
        return self._last

    async def settled(self) -> None:
        if self._last is not None:
            await self._last

    async def _mark(self, draft: str, phase: str, harness: str, session: str | None) -> None:
        await self._quietly(mark_run, draft, phase, None, (harness, session or ""), self._turn)

    async def _quietly(self, fn: Callable[..., object], draft: str, *args: object) -> Any:
        try:
            return await self._run(fn, config.PROJECT_ROOT / Path(draft), *args)
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("marking an agent run failed (%s)", type(exc).__name__)
            return None
