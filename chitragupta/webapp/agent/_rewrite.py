"""A rewrite of selected words the page asks the agent for. The server sends the prompt, refuses
every tool call of the turn, and shows the reply beside the text once the core has checked it. The
reply's own text goes to no page, buffer or log before that.
"""

import logging
import secrets
from collections.abc import Sequence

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
from chitragupta.webapp.agent._tasks import Tasks
from chitragupta.webapp.agent._turn_ask import TurnAsk
from chitragupta.webapp.agent.draft_binding import Run

log = logging.getLogger(__name__)

MAX_THREADS = 50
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


class Rewrites:
    def __init__(self, ask: TurnAsk, run: Run, tasks: Tasks, page: Page) -> None:
        self._ask = ask
        self._run, self._tasks, self._page = run, tasks, page
        self._threads: dict[str, Thread] = {}
        # The session's latest turn.
        self._turn = 0

    async def first(self, new: NewRewrite) -> Round:
        thread = Thread(
            secrets.token_hex(8),
            new.draft,
            new.action,
            new.label,
            new.instruction,
            new.ground,
            new.selected,
        )
        return await self._round(thread, named(new.short, new.selected.words), None)

    async def again(self, thread: str, words: str | None) -> Round:
        held = self._threads.get(thread)
        if held is None:
            raise NotFound(GONE)
        words = " ".join(words.split()) if words else None
        return await self._round(held, words or AGAIN, words)

    async def _round(self, thread: Thread, label: str, words: str | None) -> Round:
        asked = await self._run(prepared, thread, label, words)
        if thread.told and thread.id not in self._threads:
            raise NotFound(GONE)
        if self._ask.choosing:
            raise HandingOver
        if thread.told.get("state") == "writing":
            now = self._ask.rewrite
            raise Busy if now is not None and now.thread is thread else Checking
        return asked

    def threads(self, ids: Sequence[str]) -> list[dict]:
        return [self._threads[one].told for one in ids if one in self._threads]

    def forget(self, ids: Sequence[str]) -> None:
        for one in ids:
            self._threads.pop(one, None)

    def begins(self, asked: Round | None, turn: int) -> None:
        self._turn = turn
        if asked is None:
            return
        thread, asked.turn = asked.thread, turn
        # Told before and no longer held: forgotten while its prompt waited.
        if not thread.told:
            self._threads[thread.id] = thread
        if len(self._threads) > MAX_THREADS:
            del self._threads[next(iter(self._threads))]
        self._show(asked, "writing")

    def ends(self, asked: Round, stop: str) -> None:
        if stop != "done" or not asked.text.strip():
            self.failed(asked, _WHY.get(stop, SILENT))
        else:
            self._tasks.start(self._check(asked))

    def failed(self, asked: Round, why: str) -> None:
        self._finish(asked, why)

    def say_unshown(self) -> None:
        self._say(UNSHOWN)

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

    def _finish(
        self, asked: Round, why: str | None, reply: Rewritten | None = None, run: object = None
    ) -> None:
        why = why if asked.thread.id in self._threads else FORGOTTEN
        self._show(asked, "done" if why is None else "failed", why, reply, run)
        # Another turn's text is not the place for it.
        if self._turn == asked.turn:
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
            self._page.publish(asked.thread.told, keep=False)

    def _say(self, line: str) -> None:
        self._page.publish({"kind": "text", "agent": None, "delta": line})
