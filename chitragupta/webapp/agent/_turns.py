"""One conversation's turns: how each starts, what an item from the agent changes, and how it ends.
Every way a turn ends leaves nothing of it for the next one.
"""

from collections.abc import Callable
from typing import Any

from chitragupta.core.policy.actions import Decision, Layout
from chitragupta.webapp.agent._approval import Pending
from chitragupta.webapp.agent._approvals import Approvals
from chitragupta.webapp.agent._errors import error
from chitragupta.webapp.agent._feedback import Feedback
from chitragupta.webapp.agent._model_choice import ModelChoice
from chitragupta.webapp.agent._page_stream import Page
from chitragupta.webapp.agent._reading import Readings
from chitragupta.webapp.agent._rewrite import RewriteRelay
from chitragupta.webapp.agent._rewrite_rounds import Round
from chitragupta.webapp.agent._session_kit import Subscriber
from chitragupta.webapp.agent._summary import Asked, SummaryRelay
from chitragupta.webapp.agent._tasks import Tasks
from chitragupta.webapp.agent._turn_marks import TurnMarks, where
from chitragupta.webapp.agent._turn_runs import TurnRuns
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
from chitragupta.webapp.agent.draft_binding import Binder, Run
from chitragupta.webapp.agent.events import Choice
from chitragupta.webapp.agent.scope_files import ScopeFile

TEXT_KEPT = 8192


class Turns(SummaryRelay, RewriteRelay, Approvals):
    def __init__(
        self,
        adapter: Adapter,
        binder: Binder,
        scope_file: ScopeFile,
        layout: Layout,
        run: Run,
        *,
        closing: Callable[[], bool],
        choose: Callable[[str | None], Any],
        prompt: Callable[..., Any],
    ) -> None:
        self.adapter, self.binder = adapter, binder
        self.scope_file, self.layout, self._run = scope_file, layout, run
        self._is_closing, self.choose, self.prompt = closing, choose, prompt
        self.turn = 0
        self.running = self.resumed = self.stopped = self._readying = False
        self._resume: str | None = None
        self.background: tuple[str, ...] = ()
        self.pending: dict[str, Pending] = {}
        self.grants: set[tuple[str, ...]] = set()
        self._once: dict[str, list[str]] = {}
        self._text = ""
        self.page, self.marks = Page(), Tasks()
        self._token_log = TurnMarks(run, self.marks)
        self._feedback = Feedback(run, self.marks, self.page)
        self.readings = Readings(run, self.marks, self.page, scope_file, layout, closing)
        self._summaries, self._threads = {}, {}
        self.runs = TurnRuns(run)
        self.models = ModelChoice(self.tell_models)

    @property
    def _closing(self) -> bool:
        return self._is_closing()

    def attach(self, after: int) -> Subscriber:
        cards = [waiting.event for waiting in self.pending.values()]
        found = self.page.attach(after, self.session_event(), cards)
        # After the replay: the page drops what is numbered below what it has seen.
        self.tell_models()
        self.readings.follow()
        return found

    def detach(self) -> None:
        self.page.subscriber = None
        self.readings.follow()

    def tell_models(self) -> None:
        event = self.models.event(fixed=self.turn > 0 or self.resumed)
        if event is not None:
            self.page.publish(event, keep=False)

    def tell_session(self) -> None:
        self.page.publish(self.session_event(), keep=False)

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
            "background": bool(self.background),
            **({"note": note} if note is not None else {}),
        }

    def resumes(self, resume: str | None) -> None:
        self.resumed, self._resume = resume is not None, resume

    def free(self, asked: Asked | Round | None) -> bool:
        return not (self.running or self._adrift(asked))

    def opens(self, asked: Asked | Round | None) -> None:
        self._token_log.opens()
        self.running = self._readying = True
        self._asks(asked)

    async def ready(self, choice: Choice, still: Callable[[], None]) -> None:
        await self.models.settle(self.adapter, choice, started=self.turn > 0)
        still()
        binding = self.binder.state()
        await self._token_log.start(self.adapter, None if binding is None else binding["draft"])
        still()
        binding = self.binder.state()
        if binding is not None:
            await self.runs.start(binding["draft"], *where(self.adapter))
            still()

    def gives_up(self, asked: Asked | Round | None, *, here: bool) -> None:
        self._asks_no_more(asked)
        if here:
            self.running = self._readying = False
            # A page that attached meanwhile was told a turn runs.
            self.tell_session()

    # One step with no await: a call judged part-way would find a rewrite's tools on.
    def begins(self, text: str, asked: Asked | Round | None) -> None:
        self._readying = False
        self.turn += 1
        self.page.clear()
        self._text = ""
        said = text if asked is None else asked.label
        self.page.publish({"kind": "prompt", "agent": None, "text": said, "turn": self.turn})
        self._begins(asked)
        self.readings.begins()
        if self.turn == 1:
            self.tell_models()

    async def send(self, text: str) -> None:
        """One that fails ends the turn as the agent would have, for all that waits on its end."""
        try:
            await self.adapter.send(text)
        except Exception as exc:
            self._event(error(f"The prompt could not be sent to the agent ({type(exc).__name__})."))
            end = {"kind": "turn_end", "seq": 0, "agent": None, "stop": "error"}
            self._event({**end, "session_id": self.adapter.session_id, "resume": None})
            raise

    def renew(self, adapter: Adapter) -> None:
        self.grants.clear()
        self.page.clear()
        self._text, self.turn = "", 0
        self._token_log.forget()
        self._summaries.clear()
        self._tools_back()
        self.adapter = adapter

    def ended(self) -> None:
        self.background = ()
        self._drop_every_once()
        self.running = self._readying = False

    def crashed(self) -> None:
        self.running = False
        self._mark_turn()

    async def item(self, item: Item) -> None:
        if self.running:
            self.runs.joined(self.adapter.session_id)
        if isinstance(item, ApprovalRequest):
            await self._judge(item)
        elif isinstance(item, Withdrawn):
            self._withdrawn(item)
        elif isinstance(item, Background):
            self._subagents(item.tasks)
            self.readings.subagents(item.tasks, idle=self._idle())
            self.tell_session()
        elif isinstance(item, Unprompted):
            self._astray = True
        elif isinstance(item, Echoed):
            self._heard()
        elif isinstance(item, Reported):
            if self.models.reported(item.model):
                self.tell_models()
        else:
            self._event(dict(item))

    def _event(self, event: dict) -> None:
        kind = event["kind"]
        # The adapter's own `session` item says it is ready: send the whole event.
        if kind == "session":
            # OpenCode starts a new conversation when it cannot resume one.
            self.resumed = self.resumed and self.adapter.session_id == self._resume
            self.tell_session()
            return
        if self._withheld(event):
            return
        if kind == "text" and event["agent"] is None:
            self._text = (self._text + event["delta"])[-TEXT_KEPT:]
        elif kind == "result":
            self._drop_once(event["call"])
            self.binder.boundary("call", event["call"])
        elif kind == "turn_end" or (kind == "error" and event["fatal"]):
            self._over(event)
        self._feedback.heard(event, self.adapter)
        self.page.publish(event)
        self._asked_event(event)
        self.readings.heard(event, self.background, idle=self._idle())

    def _tools_refused(self, request: ApprovalRequest) -> Decision | None:
        return self.readings.refused(request) or super()._tools_refused(request)

    def _idle(self) -> bool:
        return not self.running and not self.background

    def _over(self, event: dict) -> None:
        if event["kind"] == "turn_end":
            event["resume"] = self.adapter.resume
        # An unprompted turn can end while a prompt waits to be sent.
        self.running = self._readying
        self._drop_every_once()
        self.binder.boundary("poll")
        self._name_run(event)
        self._mark_turn()
        self.models.retry(self.adapter)

    def _mark_turn(self) -> None:
        binding = self.binder.state()
        if binding is not None:
            self.runs.end(binding["draft"], *where(self.adapter))
        # A reading's tokens are its draft's, though the draft is not handed over.
        draft = self.readings.draft if binding is None else binding["draft"]
        self._token_log.end(self.adapter, draft)
