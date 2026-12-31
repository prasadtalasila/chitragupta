"""The token log's start line for each agent turn, and its mark for each that ends with a draft
bound.
"""

import asyncio
import logging

from chitragupta.core import config, tokens
from chitragupta.webapp.agent._tasks import Tasks
from chitragupta.webapp.agent.adapter import Adapter
from chitragupta.webapp.agent.draft_binding import Run

log = logging.getLogger(__name__)

TOKEN_HARNESS = {"claude": "claude-code", "codex": "codex", "opencode": "opencode"}


def where(adapter: Adapter) -> tuple[str, str | None]:
    return TOKEN_HARNESS[adapter.harness], adapter.session_id


class TurnMarks:
    def __init__(self, run: Run, tasks: Tasks) -> None:
        self._run, self._tasks = run, tasks
        self._log_at = self._marked_to = 0
        self._last: asyncio.Task | None = None
        self._marked_draft: str | None = None

    def opens(self) -> None:
        # Inline, not on the core executor: a queued read must not let this turn's marks in first.
        self._log_at = tokens.log_size()

    def forget(self) -> None:
        self._marked_draft = None

    async def start(self, adapter: Adapter, draft: str | None) -> None:
        """No start when the last turn marked this draft: a subagent's spend since stays with it."""
        session_id = adapter.session_id
        if session_id is None or (draft is not None and draft == self._marked_draft):
            return
        try:
            harness, environ = TOKEN_HARNESS[adapter.harness], adapter.environment
            # `wait`, not `await`: an abandoned prompt must not cancel the previous turn's mark.
            if self._last is not None:
                await asyncio.wait([self._last])
            await self._run(
                tokens.start_run, harness, session_id, draft, environ, config.PROJECT_ROOT
            )
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("starting the token log failed (%s)", type(exc).__name__)

    def end(self, adapter: Adapter, draft: str | None) -> None:
        harness, session_id = where(adapter)
        if draft is None or session_id is None:
            self._marked_draft = None
            return
        self._marked_draft = draft
        args = harness, session_id, draft, adapter.environment, config.PROJECT_ROOT
        self._last = self._tasks.start(self._mark(args, self._log_at, self._last))

    async def _mark(self, args: tuple, log_at: int, previous: asyncio.Task | None) -> None:
        # The previous turn's mark may land after this turn began: look past it, not at it.
        if previous is not None:
            await previous
        try:
            end = await self._run(tokens.mark_run, *args, max(log_at, self._marked_to))
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("marking the token log failed (%s)", type(exc).__name__)
            return
        if end is not None:
            self._marked_to = max(self._marked_to, end)
