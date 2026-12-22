"""The token log's mark for each turn that ends with a draft bound."""

import asyncio
import logging

from chitragupta.core import config, tokens
from chitragupta.webapp.agent._turn_checkpoints import TurnCheckpoints
from chitragupta.webapp.agent.adapter import Adapter
from chitragupta.webapp.agent.draft_binding import Binder, Run

log = logging.getLogger(__name__)

TOKEN_HARNESS = {"claude": "claude-code", "codex": "codex", "opencode": "opencode"}


class TurnMarks:
    """The part of `Session` that marks; `Session` sets every attribute."""

    adapter: Adapter
    binder: Binder
    _run: Run
    _checkpoints: TurnCheckpoints
    _log_at: int
    _marked_to: int
    _marks: set[asyncio.Task]
    _last_mark: asyncio.Task | None

    def _where(self) -> tuple[str, str | None]:
        return TOKEN_HARNESS[self.adapter.harness], self.adapter.session_id

    def _mark_turn(self) -> None:
        binding, session_id = self.binder.state(), self.adapter.session_id
        if binding is not None:
            self._checkpoints.end(binding["draft"], *self._where())
        if binding is None or session_id is None:
            return
        args = (
            TOKEN_HARNESS[self.adapter.harness],
            session_id,
            binding["draft"],
            self.adapter.environment,
            config.PROJECT_ROOT,
        )
        task = asyncio.create_task(self._mark(args, self._log_at, self._last_mark))
        self._last_mark = task
        self._marks.add(task)
        task.add_done_callback(self._marks.discard)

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
