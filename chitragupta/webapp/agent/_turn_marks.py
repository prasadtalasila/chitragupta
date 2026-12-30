"""The token log's start line for each agent turn, and its mark for each that ends with a draft
bound.
"""

import asyncio
import logging
from collections.abc import Callable

from chitragupta.core import config, tokens
from chitragupta.webapp.agent._errors import error
from chitragupta.webapp.agent._turn_runs import TurnRuns
from chitragupta.webapp.agent.adapter import Adapter
from chitragupta.webapp.agent.draft_binding import Binder, Run

log = logging.getLogger(__name__)

TOKEN_HARNESS = {"claude": "claude-code", "codex": "codex", "opencode": "opencode"}


class TurnMarks:
    """The part of `Session` that marks; `Session` sets every attribute."""

    adapter: Adapter
    binder: Binder
    _run: Run
    _runs: TurnRuns
    _log_at: int
    _marked_to: int
    _marks: set[asyncio.Task]
    _last_mark: asyncio.Task | None
    _marked_draft: str | None
    _read_draft: str | None
    _event: Callable[[dict], None]

    def _where(self) -> tuple[str, str | None]:
        return TOKEN_HARNESS[self.adapter.harness], self.adapter.session_id

    async def _start_turn(self) -> None:
        """No start when the last turn marked this draft: a subagent's spend since stays with it."""
        binding, session_id = self.binder.state(), self.adapter.session_id
        draft = None if binding is None else binding["draft"]
        if session_id is None or (draft is not None and draft == self._marked_draft):
            return
        try:
            harness, environ = TOKEN_HARNESS[self.adapter.harness], self.adapter.environment
            # `wait`, not `await`: an abandoned prompt must not cancel the previous turn's mark.
            if self._last_mark is not None:
                await asyncio.wait([self._last_mark])
            await self._run(
                tokens.start_run, harness, session_id, draft, environ, config.PROJECT_ROOT
            )
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("starting the token log failed (%s)", type(exc).__name__)

    async def _send(self, text: str) -> None:
        """One that fails ends the turn as the agent would have, for all that waits on its end."""
        try:
            await self.adapter.send(text)
        except Exception as exc:
            self._event(error(f"The prompt could not be sent to the agent ({type(exc).__name__})."))
            end = {"kind": "turn_end", "seq": 0, "agent": None, "stop": "error"}
            self._event({**end, "session_id": self.adapter.session_id, "resume": None})
            raise

    def _mark_turn(self) -> None:
        binding, session_id = self.binder.state(), self.adapter.session_id
        if binding is not None:
            self._runs.end(binding["draft"], *self._where())
        # A reading's tokens are its draft's, though the draft is not handed over.
        draft = self._read_draft if binding is None else binding["draft"]
        if draft is None or session_id is None:
            self._marked_draft = None
            return
        self._marked_draft = draft
        args = (
            TOKEN_HARNESS[self.adapter.harness],
            session_id,
            draft,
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
