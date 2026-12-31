"""A rewrite of selected words the page asks the agent for. The server sends the prompt, refuses
every tool call of the turn, and shows the reply beside the text once the core has checked it. The
reply's own text goes to no page, buffer or log before that.
"""

import logging
import secrets
from collections.abc import Callable, Sequence

from chitragupta.core.policy.actions import Decision
from chitragupta.core.policy.cards import MESSAGES
from chitragupta.core.refusals import NotFound, Refusal
from chitragupta.core.review.feedback import FeedbackPlace
from chitragupta.core.review.feedback.rewrite import NOT_SHOWN, RewriteRefused, Rewritten
from chitragupta.webapp.agent._page_stream import Page
from chitragupta.webapp.agent._rewrite_rounds import (
    NewRewrite,
    Round,
    Thread,
    checked_reply,
    named,
    prepared,
)
from chitragupta.webapp.agent._session_kit import Busy, Checking, HandingOver
from chitragupta.webapp.agent._summary import Asked
from chitragupta.webapp.agent._tasks import Tasks
from chitragupta.webapp.agent._turn_marks import where
from chitragupta.webapp.agent._turn_runs import TurnRuns
from chitragupta.webapp.agent.adapter import Adapter, ApprovalRequest
from chitragupta.webapp.agent.draft_binding import Run
from chitragupta.webapp.agent.events import Choice

log = logging.getLogger(__name__)

MAX_THREADS = 50
TEXT_KEPT = 16_384
AGAIN = "Again"
GONE = "The webapp no longer holds that rewrite. Select the words again."
STOPPED = "The turn was stopped before the rewrite was finished."
ERRORED = "The agent's turn ended with an error."
CRASHED = "The webapp stopped reading the agent."
RENEWED = "The conversation ended before the rewrite was finished."
SILENT = "The agent wrote no rewrite."
UNCHECKED = "The webapp could not check the rewrite. Ask again."
FORGOTTEN = "It is no longer wanted."
BESIDE = "The rewrite is beside the text."
UNSHOWN = (
    "The agent went on by itself after the rewrite, with its tools off. What it said is not "
    "shown. Send a message to go on."
)
_WHY = {"interrupted": STOPPED, "error": ERRORED}
# The Codex tools that ask. Its others start or steer a subagent, and never ask.
_CODEX_ASKS = ("shell", "apply_patch")


class RewriteRelay:
    """The part of `Turns` that asks for rewrites; `Turns` sets every attribute."""

    adapter: Adapter
    turn: int
    background: tuple[str, ...]
    prompt: Callable[..., object]
    _run: Run
    runs: TurnRuns
    marks: Tasks
    _choosing: int
    _asking: Asked | None
    _writing: Asked | None
    page: Page
    _summary_begins: Callable[[Asked | None], None]
    _summary_event: Callable[[dict], None]
    _summary_failed: Callable[[str], None]
    _threads: dict[str, Thread]
    _rewriting: Round | None = None
    # Its prompt is not sent yet.
    _rewrite_asked: Round | None = None
    # From a rewrite's prompt to the person's next one. A harness can begin a turn of its own, and
    # nothing tells which of two turns answers the rewrite.
    _tools_off: bool = False
    _unshown: bool = False
    # A turn the harness began is running.
    _astray: bool = False
    # The subagents a rewrite's turn started or steered. They outlive it.
    _barred: frozenset[str] = frozenset()

    async def rewrite(self, new: NewRewrite, choice: Choice | None) -> str:
        thread = Thread(
            secrets.token_hex(8),
            new.draft,
            new.action,
            new.label,
            new.instruction,
            new.ground,
            new.selected,
        )
        return await self._ask_for(thread, named(new.short, new.selected.words), None, choice)

    async def refine(self, thread: str, words: str | None, choice: Choice | None) -> str:
        held = self._threads.get(thread)
        if held is None:
            raise NotFound(GONE)
        words = " ".join(words.split()) if words else None
        return await self._ask_for(held, words or AGAIN, words, choice)

    async def _ask_for(
        self, thread: Thread, label: str, words: str | None, choice: Choice | None
    ) -> str:
        asked = await self._run(prepared, thread, label, words)
        if thread.told and thread.id not in self._threads:
            raise NotFound(GONE)
        if self._choosing:
            raise HandingOver
        if thread.told.get("state") == "writing":
            mine = self._rewriting is not None and self._rewriting.thread is thread
            raise Busy if mine else Checking
        await self.prompt(asked.prompt, choice, asked)  # type: ignore[misc]
        return thread.id

    def threads(self, ids: Sequence[str]) -> list[dict]:
        return [self._threads[one].told for one in ids if one in self._threads]

    def forget(self, ids: Sequence[str]) -> None:
        for one in ids:
            self._threads.pop(one, None)

    def _asks(self, asked: Asked | Round | None) -> None:
        self._asking = asked if isinstance(asked, Asked) else None
        self._rewrite_asked = asked if isinstance(asked, Round) else None

    def _asks_no_more(self, asked: Asked | Round | None) -> None:
        # A new conversation may have asked for one since.
        if self._asking is asked:
            self._asking = None
        if self._rewrite_asked is asked:
            self._rewrite_asked = None

    def _begins(self, asked: Asked | Round | None) -> None:
        self._summary_begins(asked if isinstance(asked, Asked) else None)
        self._rewriting = asked if isinstance(asked, Round) else None
        self._rewrite_asked, self._unshown = None, False
        self._tools_off = self._rewriting is not None
        if self._rewriting is None:
            return
        thread, self._rewriting.turn = self._rewriting.thread, self.turn
        # Told before and no longer held: forgotten while its prompt waited.
        if not thread.told:
            self._threads[thread.id] = thread
        if len(self._threads) > MAX_THREADS:
            del self._threads[next(iter(self._threads))]
        self._show(self._rewriting, "writing")

    def _tools_back(self) -> None:
        self._asking = self._rewrite_asked = None
        self._tools_off = self._unshown = self._astray = False
        self._barred = frozenset()

    def _adrift(self, asked: Asked | Round | None) -> bool:
        return self._astray and (self._tools_off or isinstance(asked, Round))

    def _writes_rewrite(self) -> bool:
        return (self._rewrite_asked or self._rewriting) is not None

    def _off(self) -> bool:
        return self._tools_off or self._rewrite_asked is not None

    def _tools_refused(self, request: ApprovalRequest) -> Decision | None:
        agent = request.agent
        if self._off() and agent is not None and agent not in self.background:
            self._barred |= {agent}
        if agent in self._barred or (agent is None and self._off()):
            return Decision("deny", "rewriting", message=MESSAGES["rewriting"])
        return None

    def _subagents(self, tasks: tuple[str, ...]) -> None:
        if self._off():
            self._barred |= set(tasks) - set(self.background)
        self.background = tasks

    def _withheld(self, event: dict) -> bool:
        if event["kind"] != "text":
            return False
        if event["agent"] is not None:
            return event["agent"] in self._barred
        if self._rewriting is not None:
            self._rewriting.text = (self._rewriting.text + event["delta"])[:TEXT_KEPT]
        elif self._tools_off:
            self._unshown = True
        return self._tools_off

    def _heard(self) -> None:
        # What came before was a turn the harness had begun by itself.
        for asked in (self._rewriting, self._writing):
            if asked is not None:
                asked.text = ""

    def _name_run(self, event: dict) -> None:
        if self._rewriting is not None and event.get("stop") == "done":
            self._rewriting.run = self.runs.now(self._rewriting.thread.draft, *where(self.adapter))

    def _asked_event(self, event: dict) -> None:
        self._summary_event(event)
        self._rewrite_event(event)

    def _rewrite_event(self, event: dict) -> None:
        kind = event["kind"]
        if event["agent"] is not None:
            return
        if kind == "command" and self._rewriting is not None:
            # What it says before a tool call is about the call.
            self._rewriting.text = ""
            if self.adapter.harness == "codex" and event["tool"] not in _CODEX_ASKS:
                self._barred |= set(self.background)
        elif kind == "error" and event["fatal"]:
            self._astray = False
            self._rewrite_failed(event["message"])
        elif kind == "turn_end":
            self._astray = False
            self._turn_over(event["stop"])

    def _turn_over(self, stop: str) -> None:
        asked = self._rewriting
        if asked is None:
            if self._unshown:
                self._unshown = False
                self._say(UNSHOWN)
        elif stop != "done" or not asked.text.strip():
            self._rewrite_failed(_WHY.get(stop, SILENT))
        else:
            self._rewriting = None
            # One of the marks, which the session's end waits for.
            self.marks.start(self._check(asked))

    async def _check(self, asked: Round) -> None:
        run = await asked.run  # type: ignore[misc]
        try:
            reply = await self._run(checked_reply, asked)
        except (RewriteRefused, Refusal) as why:
            self._finish(asked, str(why))
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("a rewrite could not be checked (%s)", type(exc).__name__)
            self._finish(asked, UNCHECKED)
        else:
            if run is None:
                self._finish(asked, UNCHECKED)
                return
            asked.thread.latest = reply
            comment = reply["comment"]
            asked.place = FeedbackPlace(
                id=asked.thread.id,
                line=comment["line"],
                span=comment["span"],
                quote=comment["quote"],
            )
            self._finish(asked, None, reply, run)

    def _rewrite_failed(self, why: str) -> None:
        asked, self._rewriting = self._rewriting, None
        if asked is not None:
            self._finish(asked, why)

    def ask_failed(self, summary: str, rewrite: str) -> None:
        self._summary_failed(summary)
        self._rewrite_failed(rewrite)

    def _finish(
        self, asked: Round, why: str | None, reply: Rewritten | None = None, run: object = None
    ) -> None:
        why = why if asked.thread.id in self._threads else FORGOTTEN
        self._show(asked, "done" if why is None else "failed", why, reply, run)
        # Another turn's text is not the place for it.
        if self.turn == asked.turn:
            self._say(BESIDE if why is None else f"No rewrite: {why.removeprefix(NOT_SHOWN)}")

    def _show(
        self,
        asked: Round,
        state: str,
        why: str | None = None,
        reply: Rewritten | None = None,
        run: object = None,
    ) -> None:
        asked.thread.told = asked.event(state, why, reply, run)
        if asked.thread.id in self._threads:
            self.page.publish(asked.thread.told, keep=False)

    def _say(self, line: str) -> None:
        self.page.publish({"kind": "text", "agent": None, "delta": line})
