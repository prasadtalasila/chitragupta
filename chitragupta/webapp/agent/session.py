"""One browser tab's agent: its process, its stream and its bound draft. An error, a crash, an
interrupt and a closed tab must each refuse what is pending.
"""

import asyncio
import contextlib
import itertools
import logging
from collections.abc import Callable

from chitragupta.core import tokens
from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent import _reading, _rewrite
from chitragupta.webapp.agent._approval import Pending
from chitragupta.webapp.agent._approvals import BY_CLOSED, Approvals
from chitragupta.webapp.agent._event_buffer import EventBuffer
from chitragupta.webapp.agent._feedback import FeedbackRelay
from chitragupta.webapp.agent._model_choice import ModelChoice
from chitragupta.webapp.agent._turn_runs import TurnRuns
from chitragupta.webapp.agent._session_kit import Busy, Starting, Subscriber, Working
from chitragupta.webapp.agent._page_stream import PageStream
from chitragupta.webapp.agent._rewrite_rounds import Round
from chitragupta.webapp.agent._summary import CRASHED, RENEWED, Asked, SummaryRelay
from chitragupta.webapp.agent._turn_marks import TurnMarks
from chitragupta.webapp.agent.adapter import (
    Adapter,
    ApprovalRequest,
    Background,
    Echoed,
    Item,
    Reported,
    Unprompted,
    Withdrawn,
)
from chitragupta.webapp.agent.draft_binding import Binder, Locks, Run, inline
from chitragupta.webapp.agent.events import NO_CHOICE, Choice
from chitragupta.webapp.agent.replies import RolledBack
from chitragupta.webapp.agent.scope_files import ScopeFile

log = logging.getLogger(__name__)

TEXT_KEPT = 8192

Spawn = Callable[[ScopeFile], Adapter]


class Session(PageStream, TurnMarks, FeedbackRelay, SummaryRelay, _reading.ReadingRelay, Approvals):
    def __init__(
        self,
        spawn: Spawn,
        scope_file: ScopeFile,
        layout: Layout,
        binder: Binder | None = None,
        run: Run = inline,
    ) -> None:
        self._spawn, self.scope_file, self.layout, self._run = spawn, scope_file, layout, run
        self.adapter = spawn(scope_file)
        self.binder = binder or Binder(scope_file, layout, Locks())
        self.binder.publish = self._publish
        self._seq = itertools.count(1)
        self.turn, self.running, self.resumed, self.stopped = 0, False, False, False
        self._closing = self._broken = self._rolling = self._readying = False
        self.background: tuple[str, ...] = ()
        self.buffer = EventBuffer()
        self.pending: dict[str, Pending] = {}
        self.grants: set[tuple[str, ...]] = set()
        self._once: dict[str, list[str]] = {}
        self._text = ""
        self.subscriber: Subscriber | None = None
        self._reading: asyncio.Task | None = None
        self._closed: asyncio.Task | None = None
        self._log_at = self._marked_to = 0
        self._marks: set[asyncio.Task] = set()
        self._feedback_calls: set[str] = set()
        self._resume = self._last_mark = self._marked_draft = None
        self._summaries, self._threads, self._readings = {}, {}, {}
        self._runs = TurnRuns(run)
        self.models = ModelChoice(self._tell_models)

    async def start(self, resume: str | None = None) -> None:
        self.resumed, self._resume = resume is not None, resume
        self._reading = asyncio.create_task(self._read(self.adapter))
        await self.adapter.start(resume)
        self.models.begin(self.adapter)

    async def prompt(
        self, text: str, choice: Choice | None = None, asked: Asked | Round | None = None
    ) -> int:
        if self.adapter.note is not None:
            raise Starting
        if self.running or self._closing or self._broken or self._rolling or self._adrift(asked):
            raise Busy
        # Inline, not on the core executor: a queued read must not let this turn's marks in first.
        self._log_at = tokens.log_size()
        # Running before the first await, so a second prompt or a rollback is refused meanwhile.
        self.running = self._readying = True
        self._asks(asked)
        adapter = self.adapter
        try:
            await self._ready(adapter, choice or NO_CHOICE)
        except BaseException:
            self._asks_no_more(asked)
            if self.adapter is adapter and not self._closing:
                self.running = self._readying = False
                # A page that attached meanwhile was told a turn runs.
                self._publish(self.session_event(), keep=False)
            raise
        self._readying = False
        self.turn += 1
        self.buffer, self._text = EventBuffer(), ""
        said = text if asked is None else asked.label
        self._publish({"kind": "prompt", "agent": None, "text": said, "turn": self.turn})
        self._begins(asked)
        if self.turn == 1:
            self._tell_models()
        await self._send(text)
        return self.turn

    async def _ready(self, adapter: Adapter, choice: Choice) -> None:
        await self.models.settle(adapter, choice, started=self.turn > 0)
        self._still(adapter)
        await self._start_turn()
        self._still(adapter)
        binding = self.binder.state()
        if binding is not None:
            await self._runs.start(binding["draft"], *self._where())
            self._still(adapter)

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

    async def interrupt(self) -> None:
        self._stop_readings()
        await self.adapter.interrupt()

    async def choose(self, draft: str | None) -> None:
        if self._closing:
            raise Busy
        await self._chosen(draft)
        self._publish(self.session_event(), keep=False)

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
        self._publish({"kind": "rollback", "agent": None, **rolled})
        return rolled

    async def renew(self) -> None:
        if self._closing:
            raise Busy
        await self._end()
        self.grants.clear()
        self.binder.forget()
        self.scope_file.reset()
        self.buffer, self._text, self.turn = EventBuffer(), "", 0
        self._marked_draft = None
        self._summaries.clear()
        self._tools_back()
        self.adapter = self._spawn(self.scope_file)
        self._closing = self._broken = False
        await self.start()
        self._publish(self.session_event(), keep=False)
        self._tell_models()

    async def close(self, why: str | None = None) -> None:
        self._closing = True
        await self._settle_all("closed", BY_CLOSED)
        # Before the process stops: uvicorn waits on an open stream however long that takes.
        if self.subscriber is not None and why is not None:
            self.subscriber.put(self._numbered({"kind": "closed", "agent": None, "why": why}))
            self.subscriber.end()
        # Once only, however many callers: a grace timer and the server's stop can overlap.
        if self._closed is None:
            self._closed = asyncio.create_task(self._shut())
        await asyncio.shield(self._closed)

    async def _shut(self) -> None:
        await self._end()
        self.stopped = True
        # Windows refuses to delete a file another process holds open; the
        # server removes the whole directory when it stops.
        with contextlib.suppress(OSError):
            self.scope_file.delete()

    async def _end(self) -> None:
        self._closing = True
        self._summary_failed(RENEWED)
        self._rewrite_failed(_rewrite.RENEWED)
        self.models.end()
        await self._settle_all("closed", BY_CLOSED)
        await self.adapter.stop()
        await self._reading
        self._end_readings(_reading.RENEWED, drops=True)
        await asyncio.gather(*self._marks)
        await self._runs.settled()
        await self.binder.release()
        self.background = ()
        for call in list(self._once):
            self._drop_once(call)
        self.running = self._readying = False

    async def _read(self, adapter: Adapter) -> None:
        try:
            async for item in adapter.messages():
                await self._item(item)
        # Fail closed: nothing is left waiting on an answer nobody will give.
        except Exception as exc:
            log.exception("reading the agent failed")
            message = f"The webapp stopped reading the agent ({type(exc).__name__})."
            self._publish({"kind": "error", "agent": None, "message": message, "fatal": True})
            # Nothing would answer its next call: refuse prompts until a new conversation.
            self._broken = True
            self._summary_failed(CRASHED)
            self._rewrite_failed(_rewrite.CRASHED)
            await self._settle_all("closed", BY_CLOSED)
            self.running = False
            self._mark_turn()
            await adapter.stop()
            # Only once the process has ended: its subagents run inside it.
            self.background = ()
            self._end_readings(_reading.CRASHED, drops=True)

    async def _item(self, item: Item) -> None:
        if self.running:
            self._runs.joined(self.adapter.session_id)
        if isinstance(item, ApprovalRequest):
            await self._judge(item)
        elif isinstance(item, Withdrawn):
            self._withdrawn(item)
        elif isinstance(item, Background):
            self._subagents(item.tasks)
            self._publish(self.session_event(), keep=False)
        elif isinstance(item, Unprompted):
            self._astray = True
        elif isinstance(item, Echoed):
            self._heard()
        elif isinstance(item, Reported):
            if self.models.reported(item.model):
                self._tell_models()
        else:
            self._event(dict(item))

    def _event(self, event: dict) -> None:
        kind = event["kind"]
        # The adapter's own `session` item says it is ready: send the whole event.
        if kind == "session":
            # OpenCode starts a new conversation when it cannot resume one.
            self.resumed = self.resumed and self.adapter.session_id == self._resume
            self._publish(self.session_event(), keep=False)
            return
        if self._withheld(event):
            return
        if kind == "text" and event["agent"] is None:
            self._text = (self._text + event["delta"])[-TEXT_KEPT:]
        elif kind == "result":
            self._drop_once(event["call"])
            self.binder.boundary("call", event["call"])
        elif kind == "turn_end" or (kind == "error" and event["fatal"]):
            if kind == "turn_end":
                event["resume"] = self.adapter.resume
            # An unprompted turn can end while a prompt waits to be sent.
            self.running = self._readying
            for call in list(self._once):
                self._drop_once(call)
            self.binder.boundary("poll")
            self._name_run(event)
            self._mark_turn()
            self.models.retry(self.adapter)
        self._relay(event)
        self._publish(event)
        self._asked_event(event)
