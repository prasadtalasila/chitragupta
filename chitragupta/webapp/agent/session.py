"""One browser tab's agent: its process, its stream and its bound draft.
Its tool calls are answered as `_approvals` says; an error, a crash, an
interrupt and a closed tab each refuse what is pending."""

import asyncio
import contextlib
import itertools
import logging
from collections.abc import Callable

from chitragupta.core import config, tokens
from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent._approval import Pending
from chitragupta.webapp.agent._approvals import BY_CLOSED, Approvals
from chitragupta.webapp.agent._model_choice import ModelChoice
from chitragupta.webapp.agent._turn_checkpoints import TurnCheckpoints
from chitragupta.webapp.agent._session_kit import Busy, Starting, Subscriber, Working
from chitragupta.webapp.agent.adapter import (
    Adapter,
    ApprovalRequest,
    Background,
    Item,
    Reported,
    Withdrawn,
)
from chitragupta.webapp.agent.draft_binding import Binder, Locks, Run, inline
from chitragupta.webapp.agent.events import NO_CHOICE, Choice
from chitragupta.webapp.agent.replies import RolledBack
from chitragupta.webapp.agent.scope_files import ScopeFile

log = logging.getLogger(__name__)

TEXT_KEPT = 8192
TOKEN_HARNESS = {"claude": "claude-code", "codex": "codex", "opencode": "opencode"}

Spawn = Callable[[ScopeFile], Adapter]


class Session(Approvals):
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
        self._closing = self._broken = self._rolling = False
        self.background: tuple[str, ...] = ()
        self.buffer: list[dict] = []
        self.pending: dict[str, Pending] = {}
        self.grants: set[tuple[str, ...]] = set()
        self._once: dict[str, str] = {}
        self._text = ""
        self.subscriber: Subscriber | None = None
        self._reading: asyncio.Task | None = None
        self._closed: asyncio.Task | None = None
        self._log_at = self._marked_to = 0
        self._marks: set[asyncio.Task] = set()
        self._last_mark: asyncio.Task | None = None
        self._checkpoints = TurnCheckpoints(run)
        self.models = ModelChoice(self._tell_models)

    async def start(self, resume: str | None = None) -> None:
        self.resumed = resume is not None
        self._reading = asyncio.create_task(self._read(self.adapter))
        await self.adapter.start(resume)
        self.models.begin(self.adapter)

    def attach(self) -> Subscriber:
        old, self.subscriber = self.subscriber, Subscriber()
        if old is not None:
            old.put(self._numbered({"kind": "closed", "agent": None, "why": "superseded"}))
            old.end()
        self.subscriber.put(self._numbered(self.session_event()))
        replay = [*self.buffer]
        replay += [p.event for p in self.pending.values() if all(p.event is not e for e in replay)]
        for event in replay:
            self.subscriber.put(event)
        # After the replay: the page drops what is numbered below what it has seen.
        self._tell_models()
        return self.subscriber

    def _tell_models(self) -> None:
        event = self.models.event(fixed=self.turn > 0 or self.resumed)
        if event is not None:
            self._publish(event, keep=False)

    def session_event(self) -> dict:
        note = None if self.stopped else self.adapter.note
        state = "stopped" if self.stopped else "running" if self.running else "idle"
        return {
            "kind": "session",
            "agent": None,
            "session_id": self.adapter.session_id,
            "harness": self.adapter.harness,
            "scope": self.scope_file.first,
            "state": "starting" if note is not None else state,
            "resumed": self.resumed,
            "resume": self.adapter.resume,
            "binding": self.binder.state(),
            **({"note": note} if note is not None else {}),
        }

    async def prompt(self, text: str, choice: Choice = NO_CHOICE) -> int:
        if self.adapter.note is not None:
            raise Starting
        if self.running or self._closing or self._broken or self._rolling:
            raise Busy
        # Inline, not on the core executor: a queued read must not let this turn's marks in first.
        self._log_at = tokens.log_size()
        # Running before the first await, so a second prompt or a rollback is refused meanwhile.
        self.running = True
        try:
            await self.models.settle(self.adapter, choice, started=self.turn > 0)
        except BaseException:
            self.running = False
            raise
        # Closed or renewed meanwhile: the adapter would start its process again.
        if self._closing or not self.running:
            self.running = False
            raise Busy
        binding = self.binder.state()
        if binding is not None:
            await self._checkpoints.start(binding["draft"], *self._where())
        self.turn += 1
        self.buffer, self._text = [], ""
        self._publish({"kind": "prompt", "agent": None, "text": text, "turn": self.turn})
        if self.turn == 1:
            self._tell_models()
        await self.adapter.send(text)
        return self.turn

    async def interrupt(self) -> None:
        await self.adapter.interrupt()

    async def choose(self, draft: str | None) -> None:
        if self._closing:
            raise Busy
        await self.binder.bind(draft)
        self._publish(self.session_event(), keep=False)

    async def rollback(self) -> RolledBack:
        # A subagent runs on after its parent's turn: its next write would race this.
        if self.running or self.pending or self.background or self._closing or self._rolling:
            raise Working
        self._rolling = True
        try:
            await self._checkpoints.settled()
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
        self.buffer, self._text, self.turn = [], "", 0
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
        self.models.end()
        await self._settle_all("closed", BY_CLOSED)
        await self.adapter.stop()
        await self._reading
        await asyncio.gather(*self._marks)
        await self._checkpoints.settled()
        await self.binder.release()
        self.background = ()
        for nonce in self._once.values():
            self.scope_file.remove_once(nonce)
        self._once.clear()
        self.running = False

    def _numbered(self, event: dict) -> dict:
        return {**event, "seq": next(self._seq)}

    def _publish(self, event: dict, *, keep: bool = True) -> dict:
        event = self._numbered(event)
        if keep:
            self.buffer.append(event)
        if self.subscriber is not None:
            self.subscriber.put(event)
        return event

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
            await self._settle_all("closed", BY_CLOSED)
            self.running = False
            self._mark_turn()
            await adapter.stop()

    async def _item(self, item: Item) -> None:
        if isinstance(item, ApprovalRequest):
            await self._judge(item)
        elif isinstance(item, Withdrawn):
            self._withdrawn(item)
        elif isinstance(item, Background):
            self.background = item.tasks
        elif isinstance(item, Reported):
            if self.models.reported(item.model):
                self._tell_models()
        else:
            self._event(dict(item))

    def _event(self, event: dict) -> None:
        kind = event["kind"]
        # The adapter's own `session` item says it is ready: send the whole event.
        if kind == "session":
            self._publish(self.session_event(), keep=False)
            return
        if kind == "text" and event["agent"] is None:
            self._text = (self._text + event["delta"])[-TEXT_KEPT:]
        elif kind == "result":
            self._drop_once(event["call"])
            self.binder.boundary("call", event["call"])
        elif kind == "turn_end" or (kind == "error" and event["fatal"]):
            if kind == "turn_end":
                event["resume"] = self.adapter.resume
            self.running = False
            for call in list(self._once):
                self._drop_once(call)
            self.binder.boundary("poll")
            self._mark_turn()
        self._publish(event)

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
