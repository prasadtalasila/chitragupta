"""One browser tab's agent: its process, its stream and its bound draft. An error, a crash, an
interrupt and a closed tab must each refuse what is pending.
"""

import asyncio
import contextlib
import functools
import logging
from collections.abc import Callable, Sequence

from chitragupta.core.draft.query._passages import Mode, QueryPassage
from chitragupta.core.draft.query._store import QuerySummary
from chitragupta.core.draft.query._summary import DEFAULT_WORDS
from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent import _reading, _rewrite, _summary
from chitragupta.webapp.agent._approval import Pending
from chitragupta.webapp.agent._event_buffer import EventBuffer
from chitragupta.webapp.agent._launch import Launch
from chitragupta.webapp.agent._rewrite_rounds import NewRewrite, Round
from chitragupta.webapp.agent._session_kit import Busy, DraftBound, Starting, Subscriber, Working
from chitragupta.webapp.agent._summary import Asked
from chitragupta.webapp.agent._turns import Turns
from chitragupta.webapp.agent.adapter import Adapter
from chitragupta.webapp.agent.draft_binding import Binder, Locks, Run, inline
from chitragupta.webapp.agent.events import NO_CHOICE, Choice
from chitragupta.webapp.agent.replies import RolledBack
from chitragupta.webapp.agent.scope_files import ScopeFile

log = logging.getLogger(__name__)

Spawn = Callable[[ScopeFile], Adapter]


class Session:  # pylint: disable=too-many-public-methods
    def __init__(
        self,
        spawn: Spawn,
        scope_file: ScopeFile,
        layout: Layout,
        binder: Binder | None = None,
        run: Run = inline,
    ) -> None:
        self._spawn, self.scope_file, self.layout = spawn, scope_file, layout
        self.binder = binder or Binder(scope_file, layout, Locks())
        self._closing = self._broken = self._rolling = self._gone = False
        self._launch = Launch()
        self._reading: asyncio.Task | None = None
        self._closed: asyncio.Task | None = None
        self._turns = Turns(
            spawn(scope_file),
            self.binder,
            scope_file,
            layout,
            run,
            closing=lambda: self._closing,
            choose=self.choose,
        )
        self._answers, self._approvals = self._turns.answers, self._turns.approvals
        self.binder.publish = self._turns.page.publish
        self.models = self._turns.models
        self._marks = self._turns.marks
        self._runs = self._turns.runs

    async def start(self, resume: str | None = None) -> None:
        self._turns.resumes(resume)
        self._reading = asyncio.create_task(self._read(self.adapter))
        await self._launch.start(self.adapter, resume)
        if not self._closing:
            self.models.begin(self.adapter)

    async def prompt(
        self, text: str, choice: Choice | None = None, asked: Asked | Round | None = None
    ) -> int:
        if self.adapter.note is not None:
            raise Starting
        if self._closing or self._broken or self._rolling or not self._turns.free(asked):
            raise Busy
        # Running before the first await, so a second prompt or a rollback is refused meanwhile.
        self._turns.opens(asked)
        adapter = self.adapter
        try:
            await self._turns.ready(choice or NO_CHOICE, functools.partial(self._still, adapter))
        except BaseException:
            here = self.adapter is adapter and not self._closing
            self._turns.gives_up(asked, here=here)
            raise
        self._turns.begins(text, asked)
        await self._turns.send(text)
        return self.turn

    # Closed, renewed or broken during an await: nobody would read the answer, and a prompt would
    # start the old agent again.
    def _still(self, adapter: Adapter) -> None:
        if self._closing or self._broken or self.adapter is not adapter:
            raise Busy

    # Whether the bound draft may still be written by this session: every write route reads this.
    @property
    def working(self) -> bool:
        return self.running or bool(self.pending) or bool(self.background)

    @property
    def rolling(self) -> bool:
        return self._rolling

    @property
    def adapter(self) -> Adapter:
        return self._turns.adapter

    @property
    def turn(self) -> int:
        return self._turns.turn

    @property
    def running(self) -> bool:
        return self._turns.running

    @property
    def resumed(self) -> bool:
        return self._turns.resumed

    @property
    def stopped(self) -> bool:
        return self._turns.stopped

    @property
    def background(self) -> tuple[str, ...]:
        return self._turns.ask.background

    @property
    def pending(self) -> dict[str, Pending]:
        return self._approvals.pending

    @property
    def grants(self) -> set[tuple[str, ...]]:
        return self._approvals.grants

    @property
    def buffer(self) -> EventBuffer:
        return self._turns.page.buffer

    @property
    def subscriber(self) -> Subscriber | None:
        return self._turns.page.subscriber

    def attach(self, after: int = 0) -> Subscriber:
        return self._turns.attach(after)

    def detach(self) -> None:
        self._turns.detach()

    def session_event(self) -> dict:
        return self._turns.session_event()

    async def interrupt(self) -> None:
        self._turns.readings.stop()
        await self.adapter.interrupt()

    async def cancel_reading(self, id: str) -> None:  # pylint: disable=redefined-builtin
        self._turns.readings.may_cancel(id)
        await self.interrupt()

    async def answer(self, request: str, answer: str) -> str:
        return await self._approvals.answer(request, answer)

    async def summarise(
        self,
        query: str,
        mode: Mode,
        shown: list[QueryPassage],
        choice: Choice | None,
        saved: str | None = None,
        *,
        collection: str | None = None,
        words: int = DEFAULT_WORDS,
    ) -> str:
        """Refused with a draft bound: a hostile passage could have the agent write it unasked."""
        if self.binder.state() is not None or self._turns.ask.choosing:
            raise DraftBound
        asked = Asked(query, mode, shown, saved, collection, words)
        await self.prompt(asked.prompt, choice, asked)
        return asked.id

    def writing(self, id: str) -> bool:  # pylint: disable=redefined-builtin
        asked = self._turns.ask.summary
        return asked is not None and asked.id == id

    def file_under(self, id: str, saved: str) -> None:  # pylint: disable=redefined-builtin
        self._answers.summaries.file_under(id, saved)

    def summary(self, id: str) -> QuerySummary:  # pylint: disable=redefined-builtin
        return self._answers.summaries.summary(id)

    async def rewrite(self, new: NewRewrite, choice: Choice | None) -> str:
        return await self._ask_for(await self._answers.rewrites.first(new), choice)

    async def refine(self, thread: str, words: str | None, choice: Choice | None) -> str:
        asked = await self._answers.rewrites.again(thread, words)
        return await self._ask_for(asked, choice)

    async def _ask_for(self, asked: Round, choice: Choice | None) -> str:
        await self.prompt(asked.prompt, choice, asked)
        return asked.thread.id

    def threads(self, ids: Sequence[str]) -> list[dict]:
        return self._answers.rewrites.threads(ids)

    def forget(self, ids: Sequence[str]) -> None:
        self._answers.rewrites.forget(ids)

    async def choose(self, draft: str | None) -> None:
        if self._closing:
            raise Busy
        with self._turns.ask.handing_over(draft):
            await self.binder.bind(draft)
        self._turns.tell_session()

    async def rollback(self) -> RolledBack:
        # A subagent runs on after its parent's turn: its next write would race this.
        if self.working or self._closing or self._rolling:
            raise Working
        self._rolling = True
        try:
            await self._runs.settled()
            rolled = await self.binder.rollback()
        finally:
            self._rolling = False
        self._turns.page.publish({"kind": "rollback", "agent": None, **rolled})
        return rolled

    async def renew(self) -> None:
        if self._closing:
            raise Busy
        await self._end()
        # Closed meanwhile: a new agent would run on with nobody to stop it.
        if self._gone:
            raise Busy
        self.binder.forget()
        self.scope_file.reset()
        self._turns.renew(self._spawn(self.scope_file))
        self._closing = self._broken = False
        await self.start()
        self._turns.tell_session()
        self._turns.tell_models()

    async def close(self, why: str | None = None) -> None:
        self._closing = self._gone = True
        await self._approvals.settle_all()
        # Before the process stops: uvicorn waits on an open stream however long that takes.
        if why is not None:
            self._turns.page.close(why)
        # Once only, however many callers: a grace timer and the server's stop can overlap.
        if self._closed is None:
            self._closed = asyncio.create_task(self._shut())
        await asyncio.shield(self._closed)

    async def _shut(self) -> None:
        await self._end()
        self._turns.stopped = True
        # Windows refuses to delete a file another process holds open; the
        # server removes the whole directory when it stops.
        with contextlib.suppress(OSError):
            self.scope_file.delete()

    async def _end(self) -> None:
        self._closing = True
        self._answers.failed(_summary.RENEWED, _rewrite.RENEWED)
        self.models.end()
        await self._approvals.settle_all()
        await self._launch.stop(self.adapter)
        await self._reading
        self._turns.readings.end(_reading.RENEWED, drops=True)
        await asyncio.gather(*self._marks)
        await self._runs.settled()
        await self.binder.release()
        self._turns.ended()

    async def _read(self, adapter: Adapter) -> None:
        try:
            async for item in adapter.messages():
                await self._turns.item(item)
        # Fail closed: nothing is left waiting on an answer nobody will give.
        except Exception as exc:
            log.exception("reading the agent failed")
            message = f"The webapp stopped reading the agent ({type(exc).__name__})."
            self._turns.page.publish(
                {"kind": "error", "agent": None, "message": message, "fatal": True}
            )
            # Nothing would answer its next call: refuse prompts until a new conversation.
            self._broken = True
            self._answers.failed(_summary.CRASHED, _rewrite.CRASHED)
            await self._approvals.settle_all()
            self._turns.crashed()
            await adapter.stop()
            # Only once the process has ended: its subagents run inside it.
            self._turns.ask.background = ()
            self._turns.readings.end(_reading.CRASHED, drops=True)
