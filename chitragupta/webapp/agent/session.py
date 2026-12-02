"""One browser tab's agent. Every tool call is judged by `decide`; an *ask*
waits for the person with no timeout; an error, a crash, an interrupt and a
closed tab each refuse. Nothing here allows a call `decide` did not."""

import asyncio
import contextlib
import itertools
import logging
from collections.abc import Callable

from chitragupta.core.policy.decide import Decision, Layout
from chitragupta.core.policy.several import decide_all
from chitragupta.webapp.agent import _approval, _signoff
from chitragupta.webapp.agent._approval import Pending
from chitragupta.webapp.agent.adapter import Adapter, ApprovalRequest, Item, Withdrawn
from chitragupta.webapp.agent.scope_files import ScopeFile

log = logging.getLogger(__name__)

BY_PERSON = "Refused by the person."
BY_CLOSED = "Refused: the conversation ended before the person answered."
BY_INTERRUPT = "Refused: the turn was interrupted before the person answered."
BY_CHANGED = "Refused: the call changed while it waited for an answer."
UNJUDGED = "Refused: the webapp could not judge this call, so it refuses it."
TEXT_KEPT = 8192

Spawn = Callable[[ScopeFile], Adapter]


class NoRequest(LookupError):
    pass


class NotOffered(ValueError):
    pass


class Busy(RuntimeError):
    pass


class CardMoved(RuntimeError):
    pass


class Subscriber:
    def __init__(self) -> None:
        self._queue: asyncio.Queue = asyncio.Queue()

    def put(self, event: dict) -> None:
        self._queue.put_nowait(event)

    def end(self) -> None:
        self._queue.put_nowait(None)

    async def get(self) -> dict | None:
        return await self._queue.get()


class Session:
    def __init__(self, spawn: Spawn, scope_file: ScopeFile, layout: Layout) -> None:
        self._spawn, self.scope_file, self.layout = spawn, scope_file, layout
        self.adapter = spawn(scope_file)
        self._seq = itertools.count(1)
        self.turn, self.running, self.resumed, self.stopped = 0, False, False, False
        self._closing = self._broken = False
        self.buffer: list[dict] = []
        self.pending: dict[str, Pending] = {}
        self.grants: set[tuple[str, ...]] = set()
        self._once: dict[str, str] = {}
        self._text = ""
        self.subscriber: Subscriber | None = None
        self._reading: asyncio.Task | None = None
        self._closed: asyncio.Task | None = None

    async def start(self, resume: str | None = None) -> None:
        self.resumed = resume is not None
        self._reading = asyncio.create_task(self._read(self.adapter))
        await self.adapter.start(resume)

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
        return self.subscriber

    def session_event(self) -> dict:
        state = "stopped" if self.stopped else "running" if self.running else "idle"
        return {
            "kind": "session",
            "agent": None,
            "session_id": self.adapter.session_id,
            "harness": self.adapter.harness,
            "scope": self.scope_file.first,
            "state": state,
            "resumed": self.resumed,
            "resume": self.adapter.resume,
        }

    async def prompt(self, text: str) -> int:
        if self.running or self._closing or self._broken:
            raise Busy
        self.turn += 1
        self.buffer, self._text, self.running = [], "", True
        self._publish({"kind": "prompt", "agent": None, "text": text, "turn": self.turn})
        await self.adapter.send(text)
        return self.turn

    async def interrupt(self) -> None:
        await self.adapter.interrupt()

    async def answer(self, request: str, answer: str) -> str:
        found = self.pending.get(request)
        if found is None:
            raise NoRequest(request)
        if answer not in found.decision.answers:
            raise NotOffered(answer)
        if answer != "deny" and found.decision.reason == "sign_off":
            self._recheck(found)
        del self.pending[request]
        if answer == "deny":
            await self._refuse(found.request, found.decision.reason, BY_PERSON, "person", found)
            return "deny"
        try:
            await self._allow(found.request, found, answer == "conversation")
        except OSError:
            log.exception("could not write the one-shot entry")
            await self._refuse(found.request, "error", UNJUDGED, "policy", found)
            return "deny"
        return "allow"

    async def renew(self) -> None:
        if self._closing:
            raise Busy
        await self._end()
        self.grants.clear()
        self.scope_file.reset()
        self.buffer, self._text, self.turn = [], "", 0
        self.adapter = self._spawn(self.scope_file)
        self._closing = self._broken = False
        await self.start()
        self._publish(self.session_event(), keep=False)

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
        await self._settle_all("closed", BY_CLOSED)
        await self.adapter.stop()
        await self._reading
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
            await adapter.stop()

    async def _item(self, item: Item) -> None:
        if isinstance(item, ApprovalRequest):
            await self._judge(item)
        elif isinstance(item, Withdrawn):
            self._withdrawn(item)
        else:
            self._event(dict(item))

    def _event(self, event: dict) -> None:
        kind = event["kind"]
        if kind == "text" and event["agent"] is None:
            self._text = (self._text + event["delta"])[-TEXT_KEPT:]
        elif kind == "result":
            self._drop_once(event["call"])
        elif kind == "turn_end" or (kind == "error" and event["fatal"]):
            if kind == "turn_end":
                event["resume"] = self.adapter.resume
            self.running = False
            for call in list(self._once):
                self._drop_once(call)
        self._publish(event)

    async def _judge(self, request: ApprovalRequest) -> None:
        if self._closing:
            await self._refuse(request, "closed", BY_CLOSED, "closed")
            return
        try:
            decision = decide_all(request.actions, self.scope_file.scope, self.layout)
            if decision.verdict == "ask" and self._held(decision):
                await self._allow(request, None, False)
            elif decision.verdict == "allow":
                await self.adapter.answer(request, True)
            elif decision.verdict == "deny":
                await self._refuse(request, decision.reason, decision.message or "", "policy")
            else:
                self._ask(request, decision)
        except Exception:
            log.exception("judging a tool call failed")
            await self._refuse(request, "error", UNJUDGED, "policy")

    # Every key held, and at least one: a joined ask with a call that has no
    # grant carries none, and must ask.
    def _held(self, decision: Decision) -> bool:
        return bool(decision.grants) and all(grant in self.grants for grant in decision.grants)

    def _ask(self, request: ApprovalRequest, decision: Decision) -> None:
        card = decision.card or ""
        if decision.reason == "sign_off":
            card = _signoff.card(_approval.subject(request), self.layout.root)
        draft = self.scope_file.scope.draft
        event = _approval.approval(request, decision, card, draft, self._text, self.layout.root)
        self.pending[request.request] = Pending(request, decision, self._publish(event))

    def _recheck(self, found: Pending) -> None:
        card = _signoff.card(_approval.subject(found.request), self.layout.root)
        if card != found.event["card"]:
            found.event = self._publish({**found.event, "card": card})
            raise CardMoved(found.request.request)

    async def _allow(self, request: ApprovalRequest, found: Pending | None, keep: bool) -> None:
        words = _approval.once_words(request)
        if words is not None:
            self._once[request.call or request.request] = self.scope_file.add_once(words)
        if keep and found is not None:
            self.grants.update(found.decision.grants)
        if found is not None:
            self._answered(found, "allow")
        await self.adapter.answer(request, True)

    def _answered(self, found: Pending, verdict: str) -> None:
        self._publish(_approval.answered(found, verdict))

    async def _refuse(self, request, reason, message, by, found: Pending | None = None) -> None:
        if found is not None:
            self._answered(found, "deny")
        self._drop_once(request.call or request.request)
        self._refusal(request, reason, message, by)
        await self.adapter.answer(request, False, message)

    def _withdrawn(self, item: Withdrawn) -> None:
        found = self.pending.pop(item.request, None)
        if found is None:
            return
        self._answered(found, "deny")
        message = {"interrupt": BY_INTERRUPT, "closed": BY_CLOSED}.get(item.by, BY_CHANGED)
        self._refusal(found.request, found.decision.reason, message, item.by)

    def _refusal(self, request: ApprovalRequest, reason: str, message: str, by: str) -> None:
        self._publish(_approval.refusal(request, reason, message, by, self.layout.root))

    async def _settle_all(self, by: str, message: str) -> None:
        settled, self.pending = list(self.pending.values()), {}
        for found in settled:
            await self._refuse(found.request, found.decision.reason, message, by, found)

    def _drop_once(self, call: str | None) -> None:
        nonce = self._once.pop(call, None) if call is not None else None
        if nonce is not None:
            self.scope_file.remove_once(nonce)
