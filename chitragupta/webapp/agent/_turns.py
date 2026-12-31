"""One conversation's turns: how each starts, what an item from the agent changes, and how it ends.
Every way a turn ends leaves nothing of it for the next one.
"""

from collections.abc import Awaitable, Callable

from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent._answers import Answers
from chitragupta.webapp.agent._approvals import Approvals
from chitragupta.webapp.agent._errors import error
from chitragupta.webapp.agent._feedback import Feedback
from chitragupta.webapp.agent._model_choice import ModelChoice
from chitragupta.webapp.agent._page_stream import Page
from chitragupta.webapp.agent._reading import Readings
from chitragupta.webapp.agent._rewrite_rounds import Round
from chitragupta.webapp.agent._session_kit import Subscriber
from chitragupta.webapp.agent._summary import Asked
from chitragupta.webapp.agent._tasks import Tasks
from chitragupta.webapp.agent._turn_ask import TurnAsk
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


class Turns:
    def __init__(
        self,
        adapter: Adapter,
        binder: Binder,
        scope_file: ScopeFile,
        layout: Layout,
        run: Run,
        *,
        closing: Callable[[], bool],
        choose: Callable[[str | None], Awaitable[None]],
    ) -> None:
        self.adapter, self.binder = adapter, binder
        self._scope_file = scope_file
        self.turn = 0
        self.running = self.resumed = self.stopped = self._readying = False
        self._resume: str | None = None
        self.page, self.marks, self.ask = Page(), Tasks(), TurnAsk()
        ask = self.ask
        self._token_log = TurnMarks(run, self.marks)
        self._feedback = Feedback(run, self.marks, self.page)
        readings = self.readings = Readings(run, self.marks, self.page, scope_file, layout, closing)
        self.approvals = Approvals(
            adapter,
            scope_file,
            layout,
            self.page,
            closing=closing,
            choose=choose,
            refused=lambda request: readings.refused(request) or ask.refused(request),
            reads_quotes=ask.reads_quotes,
        )
        self.answers = Answers(ask, run, self.marks, self.page)
        self.runs = TurnRuns(run)
        self.models = ModelChoice(self.tell_models)

    def attach(self, after: int) -> Subscriber:
        cards = [waiting.event for waiting in self.approvals.pending.values()]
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
            "scope": self._scope_file.first,
            "state": "starting" if note is not None else state,
            "resumed": self.resumed,
            "resume": self.adapter.resume,
            "binding": self.binder.state(),
            "background": bool(self.ask.background),
            **({"note": note} if note is not None else {}),
        }

    def resumes(self, resume: str | None) -> None:
        self.resumed, self._resume = resume is not None, resume

    def free(self, asked: Asked | Round | None) -> bool:
        return not (self.running or self.ask.adrift(asked))

    def opens(self, asked: Asked | Round | None) -> None:
        self._token_log.opens()
        self.running = self._readying = True
        self.ask.waits(asked)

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
        self.ask.waits_no_more(asked)
        if here:
            self.running = self._readying = False
            # A page that attached meanwhile was told a turn runs.
            self.tell_session()

    # One step with no await: a call judged part-way would find a rewrite's tools on.
    def begins(self, text: str, asked: Asked | Round | None) -> None:
        self._readying = False
        self.turn += 1
        self.page.clear()
        self.approvals.begins()
        said = text if asked is None else asked.label
        self.page.publish({"kind": "prompt", "agent": None, "text": said, "turn": self.turn})
        self.answers.begins(asked, self.turn)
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
        self.page.clear()
        self.approvals.renew(adapter)
        self.turn = 0
        self._token_log.forget()
        self.answers.renew()
        self.adapter = adapter

    def ended(self) -> None:
        self.ask.background = ()
        self.approvals.drop_every_once()
        self.running = self._readying = False

    def crashed(self) -> None:
        self.running = False
        self._mark_turn()

    async def item(self, item: Item) -> None:
        if self.running:
            self.runs.joined(self.adapter.session_id)
        if isinstance(item, ApprovalRequest):
            self.binder.boundary("poll")
            await self.approvals.judge(item)
        elif isinstance(item, Withdrawn):
            self.approvals.withdrawn(item)
        elif isinstance(item, Background):
            self.ask.subagents(item.tasks)
            self.readings.subagents(item.tasks, idle=self._idle())
            self.tell_session()
        elif isinstance(item, Unprompted):
            self.ask.astray = True
        elif isinstance(item, Echoed):
            self.ask.starts_over()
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
        if self.ask.withheld(event):
            return
        if kind == "text" and event["agent"] is None:
            self.approvals.heard(event["delta"])
        elif kind == "result":
            self.approvals.drop_once(event["call"])
            self.binder.boundary("call", event["call"])
        elif kind == "turn_end" or (kind == "error" and event["fatal"]):
            self._over(event)
        self._feedback.heard(event, self.adapter)
        self.page.publish(event)
        self.answers.heard(event, self.adapter.harness, self.models.running)
        self.readings.heard(event, self.ask.background, idle=self._idle())

    def _idle(self) -> bool:
        return not self.running and not self.ask.background

    def _over(self, event: dict) -> None:
        if event["kind"] == "turn_end":
            event["resume"] = self.adapter.resume
        # An unprompted turn can end while a prompt waits to be sent.
        self.running = self._readying
        self.approvals.drop_every_once()
        self.binder.boundary("poll")
        rewrite = self.ask.rewrite
        # Before the mark, which closes the run in the journal.
        if rewrite is not None and event.get("stop") == "done":
            rewrite.run = self.runs.now(rewrite.thread.draft, *where(self.adapter))
        self._mark_turn()
        self.models.retry(self.adapter)

    def _mark_turn(self) -> None:
        binding = self.binder.state()
        if binding is not None:
            self.runs.end(binding["draft"], *where(self.adapter))
        # A reading's tokens are its draft's, though the draft is not handed over.
        draft = self.readings.draft if binding is None else binding["draft"]
        self._token_log.end(self.adapter, draft)
