"""What the page asked this turn for, and what that takes from the agent: the tools of a rewrite's
turn, and a bound draft while quoted passages are read. Pure: nothing here waits or publishes.
"""

import contextlib
from collections.abc import Iterator

from chitragupta.core.policy.actions import Decision
from chitragupta.core.policy.cards import MESSAGES
from chitragupta.webapp.agent._rewrite_rounds import Round
from chitragupta.webapp.agent._session_kit import RewriteRuns, SummaryRuns
from chitragupta.webapp.agent._summary import TEXT_KEPT, Asked
from chitragupta.webapp.agent.adapter import ApprovalRequest

# The Codex tools that ask. Its others start or steer a subagent, and never ask.
_CODEX_ASKS = ("shell", "apply_patch")


class TurnAsk:
    def __init__(self) -> None:
        # Its prompt is not sent yet.
        self._waiting: Asked | Round | None = None
        self.now: Asked | Round | None = None
        # From a rewrite's prompt to the person's next one. A harness can begin a turn of its own,
        # and nothing tells which of two turns answers the rewrite.
        self._tools_off = False
        self._unshown = False
        # A turn the harness began is running.
        self.astray = False
        # The subagents a rewrite's turn started or steered. They outlive it.
        self._barred: frozenset[str] = frozenset()
        self._read_passages = False
        self.choosing = 0
        # The subagents that run, past their parent's turn too.
        self.background: tuple[str, ...] = ()

    @property
    def summary(self) -> Asked | None:
        return self.now if isinstance(self.now, Asked) else None

    @property
    def rewrite(self) -> Round | None:
        return self.now if isinstance(self.now, Round) else None

    def waits(self, asked: Asked | Round | None) -> None:
        self._waiting = asked

    def waits_no_more(self, asked: Asked | Round | None) -> None:
        # A new conversation may have asked for one since.
        if self._waiting is asked:
            self._waiting = None

    # In one step: a call judged between the two would find a rewrite's tools on.
    def begins(self, asked: Asked | Round | None) -> None:
        self.now, self._waiting = asked, None
        self._tools_off, self._unshown = isinstance(asked, Round), False
        # A subagent of an earlier summary may still run.
        still = self._read_passages and bool(self.background)
        self._read_passages = isinstance(asked, Asked) or still

    def taken(self) -> Asked | Round | None:
        """What the turn was asked for, which ends with this."""
        asked, self.now = self.now, None
        return asked

    def renew(self) -> None:
        self._waiting = None
        self._tools_off = self._unshown = self.astray = False
        self._barred = frozenset()

    def adrift(self, asked: Asked | Round | None) -> bool:
        return self.astray and (self._tools_off or isinstance(asked, Round))

    def reads_quotes(self) -> bool:
        """Whether the agent, or a subagent that outlives its summary, may be acting on passages."""
        asked = isinstance(self._waiting, Asked) or isinstance(self.now, Asked)
        return asked or (self._read_passages and bool(self.background))

    @contextlib.contextmanager
    def handing_over(self, draft: str | None) -> Iterator[None]:
        """No draft is bound until a summary's turn ends, and every subagent that read the passages
        with it; and no summary or rewrite is asked for meanwhile.
        """
        if draft is not None and self.reads_quotes():
            raise SummaryRuns
        if draft is not None and (isinstance(self._waiting, Round) or isinstance(self.now, Round)):
            raise RewriteRuns
        self.choosing += 1
        try:
            yield
        finally:
            self.choosing -= 1

    def _off(self) -> bool:
        return self._tools_off or isinstance(self._waiting, Round)

    def refused(self, request: ApprovalRequest) -> Decision | None:
        agent = request.agent
        if self._off() and agent is not None and agent not in self.background:
            self._barred |= {agent}
        if agent in self._barred or (agent is None and self._off()):
            return Decision("deny", "rewriting", message=MESSAGES["rewriting"])
        return None

    def subagents(self, tasks: tuple[str, ...]) -> None:
        if self._off():
            self._barred |= set(tasks) - set(self.background)
        self.background = tasks

    def withheld(self, event: dict) -> bool:
        """Takes the answer's text, and says whether the page may not be told this event."""
        if event["kind"] != "text":
            return False
        if event["agent"] is not None:
            return event["agent"] in self._barred
        if self.now is not None:
            self.now.text = (self.now.text + event["delta"])[:TEXT_KEPT]
        elif self._tools_off:
            self._unshown = True
        return self._tools_off

    # What came before was a turn the harness had begun by itself, or is about a tool call.
    def starts_over(self) -> None:
        if self.now is not None:
            self.now.text = ""

    def called(self, tool: str, harness: str) -> None:
        self.starts_over()
        if self.rewrite is not None and harness == "codex" and tool not in _CODEX_ASKS:
            self._barred |= set(self.background)

    def spoke_unshown(self) -> bool:
        """Whether a stray turn said something the page was not told; true once for each."""
        unshown, self._unshown = self._unshown, False
        return unshown
