"""The summary or the rewrite a turn was asked for, from its prompt to its outcome."""

from chitragupta.webapp.agent._page_stream import Page
from chitragupta.webapp.agent._rewrite import Rewrites
from chitragupta.webapp.agent._rewrite_rounds import Round
from chitragupta.webapp.agent._summary import Asked, Summaries
from chitragupta.webapp.agent._tasks import Tasks
from chitragupta.webapp.agent._turn_ask import TurnAsk
from chitragupta.webapp.agent.draft_binding import Run
from chitragupta.webapp.agent.events import Harness


class Answers:
    def __init__(self, ask: TurnAsk, run: Run, tasks: Tasks, page: Page) -> None:
        self._ask = ask
        self.summaries = Summaries(run, tasks, page)
        self.rewrites = Rewrites(ask, run, tasks, page)

    def begins(self, asked: Asked | Round | None, turn: int) -> None:
        self._ask.begins(asked)
        if isinstance(asked, Asked):
            self.summaries.begins(asked)
        self.rewrites.begins(self._ask.rewrite, turn)

    def heard(self, event: dict, harness: Harness, model: str | None) -> None:
        kind = event["kind"]
        if event["agent"] is not None:
            return
        if kind == "command":
            self._ask.called(event["tool"], harness)
        elif kind == "error" and event["fatal"]:
            self._ask.astray = False
            self.failed(event["message"], event["message"])
        elif kind == "turn_end":
            self._ask.astray = False
            self._ends(event["stop"], harness, model)

    def _ends(self, stop: str, harness: Harness, model: str | None) -> None:
        asked = self._ask.taken()
        if isinstance(asked, Asked):
            self.summaries.ends(asked, stop, harness=harness, model=model)
        elif asked is not None:
            self.rewrites.ends(asked, stop)
        elif self._ask.spoke_unshown():
            self.rewrites.say_unshown()

    def failed(self, summary: str, rewrite: str) -> None:
        """Each reason is for one of the two, in its own words."""
        asked = self._ask.taken()
        if isinstance(asked, Asked):
            self.summaries.failed(asked, summary)
        elif asked is not None:
            self.rewrites.failed(asked, rewrite)

    def renew(self) -> None:
        self.summaries.renew()
        self._ask.renew()
