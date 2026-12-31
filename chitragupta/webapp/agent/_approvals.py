"""How a session answers the agent's tool calls: `decide_all` judges each, an
*ask* waits for the person with no timeout, and every way a card can end
unanswered refuses it. Nothing here allows a call `decide` did not."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

from chitragupta.core import security_log
from chitragupta.core.policy.actions import Decision, Layout
from chitragupta.core.policy.several import decide_all, decide_quoted
from chitragupta.webapp.agent import _approval, _signoff
from chitragupta.webapp.agent._approval import Pending
from chitragupta.webapp.agent._page_stream import Page
from chitragupta.webapp.agent._session_kit import CardMoved, NoRequest, NotOffered
from chitragupta.webapp.agent.adapter import Adapter, ApprovalRequest, Withdrawn
from chitragupta.webapp.agent.scope_files import ScopeFile

log = logging.getLogger(__name__)

BY_PERSON = "Refused by the person."
BY_CLOSED = "Refused: the conversation ended before the person answered."
BY_INTERRUPT = "Refused: the turn was interrupted before the person answered."
BY_CHANGED = "Refused: the call changed while it waited for an answer."
UNJUDGED = "Refused: the webapp could not judge this call, so it refuses it."
JUDGE_TRIES = 3
TEXT_KEPT = 8192


class Approvals:
    def __init__(
        self,
        adapter: Adapter,
        scope_file: ScopeFile,
        layout: Layout,
        page: Page,
        *,
        closing: Callable[[], bool],
        choose: Callable[[str | None], Awaitable[None]],
        refused: Callable[[ApprovalRequest], Decision | None],
        reads_quotes: Callable[[], bool],
    ) -> None:
        self._adapter = adapter
        self._scope_file, self._layout, self._page = scope_file, layout, page
        self._closing, self._choose = closing, choose
        self._tools_refused, self._reads_quotes = refused, reads_quotes
        self.pending: dict[str, Pending] = {}
        self.grants: set[tuple[str, ...]] = set()
        self._once: dict[str, list[str]] = {}
        # What the agent said in this turn, for a card.
        self._text = ""

    def heard(self, delta: str) -> None:
        self._text = (self._text + delta)[-TEXT_KEPT:]

    def begins(self) -> None:
        self._text = ""

    def renew(self, adapter: Adapter) -> None:
        self._adapter = adapter
        self.grants.clear()
        self._text = ""

    async def answer(self, request: str, answer: str) -> str:
        found = self.pending.get(request)
        if found is None:
            raise NoRequest(request)
        if answer not in found.decision.answers:
            raise NotOffered(answer)
        self._log(_approval.logged_answer(found.request, answer))
        if answer != "deny" and found.decision.reason == "sign_off":
            self._recheck(found)
        if answer == "draft":
            await self._choose(found.decision.bind)
        # Withdrawn while the snapshot ran: already refused. A newer card can have the same id.
        if self.pending.get(request) is not found:
            raise NoRequest(request)
        del self.pending[request]
        if answer == "deny":
            await self._refuse(found.request, found.decision.reason, BY_PERSON, "person", found)
            return "deny"
        try:
            await self._allow(found.request, found, answer == "conversation", answer != "draft")
        except OSError:
            log.exception("could not write the one-shot entry")
            await self._refuse(found.request, "error", UNJUDGED, "policy", found)
            return "deny"
        return "allow"

    async def judge(self, request: ApprovalRequest) -> None:
        if self._closing():
            await self._refuse(request, "closed", BY_CLOSED, "closed")
            return
        try:
            started = time.monotonic()
            decision = await self._decided(request)
            if self._closing():
                await self._refuse(request, "closed", BY_CLOSED, "closed")
                return
            self._log_decision(request, decision, started)
            if decision.verdict == "ask" and self._held(decision):
                await self._allow(request, None, False)
                self._log(_approval.logged_answer(request, "conversation", "grant"))
            elif decision.verdict == "allow":
                await self._adapter.answer(request, True)
            elif decision.verdict == "deny":
                await self._refuse(request, decision.reason, decision.message or "", "policy")
            else:
                self._ask(request, decision)
        except Exception:
            log.exception("judging a tool call failed")
            await self._refuse(request, "error", UNJUDGED, "policy")

    # Off the event loop, since a recursive search walks its tree. The thread is handed the scope
    # as parsed and the frozen layout, and reads only the file system. A decision is applied only
    # if the scope it was made under still holds when it returns.
    async def _decided(self, request: ApprovalRequest) -> Decision:
        judge = decide_all if self._adapter.harness == "claude" else decide_quoted
        for _ in range(JUDGE_TRIES):
            refused = self._tools_refused(request)
            if refused is not None:
                return refused
            held = self._scope_file.scope
            decision = await asyncio.to_thread(judge, request.actions, held, self._layout)
            if self._closing() or self._scope_file.scope == held:
                return self._tools_refused(request) or decision
        raise RuntimeError("the scope changed on every judgement")

    def _log(self, event: dict) -> None:
        security_log.write(self._layout.root, event)

    # Logging never changes a verdict, and never drops one: an event that cannot be built is
    # logged by its id and verdict, marked `unlogged`.
    def _log_decision(self, request: ApprovalRequest, decision: Decision, started: float) -> None:
        try:
            self._logged_decision(request, decision, started)
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            kept = {"event": "decision", "id": request.call, "verdict": decision.verdict}
            self._log({**kept, "reason": decision.reason, "unlogged": type(exc).__name__})

    def _logged_decision(
        self, request: ApprovalRequest, decision: Decision, started: float
    ) -> None:
        draft = self._scope_file.scope.draft
        scope = "read" if draft is None else f"draft:{draft}"
        event = _approval.logged_decision(
            request, decision, self._adapter.harness, self._adapter.session_id, scope
        )
        self._log({**event, "ms": round((time.monotonic() - started) * 1000)})

    # Every key held, and at least one: a joined ask with a call that has no
    # grant carries none, and must ask.
    # A quoted passage may ask for the call, so then no earlier answer counts.
    def _held(self, decision: Decision) -> bool:
        if self._reads_quotes():
            return False
        return bool(decision.grants) and all(grant in self.grants for grant in decision.grants)

    def _ask(self, request: ApprovalRequest, decision: Decision) -> None:
        card = decision.card or ""
        if decision.reason == "sign_off":
            card = _signoff.card(_approval.subject(request), self._layout.root)
        draft = self._scope_file.scope.draft
        event = _approval.approval(request, decision, card, draft, self._text, self._layout.root)
        self.pending[request.request] = Pending(request, decision, self._page.publish(event))

    def _recheck(self, found: Pending) -> None:
        card = _signoff.card(_approval.subject(found.request), self._layout.root)
        if card != found.event["card"]:
            found.event = self._page.publish({**found.event, "card": card})
            raise CardMoved(found.request.request)

    # A *for this draft* answer changes the scope and adds no one-shot entry:
    # the guard then holds the call to the bound draft's paths.
    async def _allow(
        self, request: ApprovalRequest, found: Pending | None, keep: bool, once: bool = True
    ) -> None:
        words = _approval.once_words(request) if once else None
        if words is not None:
            # A list: a harness may ask twice under one call before it runs, and each entry is
            # used up by its own command.
            nonce = self._scope_file.add_once(words)
            self._once.setdefault(request.call or request.request, []).append(nonce)
        if keep and found is not None:
            self.grants.update(found.decision.grants)
        if found is not None:
            self._answered(found, "allow")
        await self._adapter.answer(request, True)

    def _answered(self, found: Pending, verdict: str) -> None:
        self._page.publish(_approval.answered(found, verdict))

    async def _refuse(self, request, reason, message, by, found: Pending | None = None) -> None:
        if found is not None:
            self._answered(found, "deny")
        self.drop_once(request.call or request.request)
        self._refusal(request, reason, message, by)
        await self._adapter.answer(request, False, message)

    def withdrawn(self, item: Withdrawn) -> None:
        found = self.pending.pop(item.request, None)
        if found is None:
            return
        self._log(_approval.logged_answer(found.request, "closed"))
        self._answered(found, "deny")
        message = {"interrupt": BY_INTERRUPT, "closed": BY_CLOSED}.get(item.by, BY_CHANGED)
        self._refusal(found.request, found.decision.reason, message, item.by)

    def _refusal(self, request: ApprovalRequest, reason: str, message: str, by: str) -> None:
        self._page.publish(_approval.refusal(request, reason, message, by, self._layout.root))

    async def settle_all(self) -> None:
        settled, self.pending = list(self.pending.values()), {}
        for found in settled:
            self._log(_approval.logged_answer(found.request, "closed"))
            await self._refuse(found.request, found.decision.reason, BY_CLOSED, "closed", found)

    def drop_once(self, call: str | None) -> None:
        for nonce in self._once.pop(call, []):
            self._scope_file.remove_once(nonce)

    def drop_every_once(self) -> None:
        for call in list(self._once):
            self.drop_once(call)
