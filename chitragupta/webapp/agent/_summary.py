"""A summary the page asks the agent for: the server sends the prompt, keeps the reply's text,
checks it and files it. The page never sends a summary's text, so what is saved is what the agent
wrote.
"""

import asyncio
import logging
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field

from chitragupta.core.draft.query._passages import Mode, QueryPassage, ref_of
from chitragupta.core.draft.query._store import QuerySummary, attach_summary, now
from chitragupta.core.draft.query._summary import check_summary, summary_label, summary_prompt
from chitragupta.core.refusals import NotFound
from chitragupta.webapp.agent._model_choice import ModelChoice
from chitragupta.webapp.agent._session_kit import DraftBound, RewriteRuns, SummaryRuns
from chitragupta.webapp.agent.adapter import Adapter
from chitragupta.webapp.agent.draft_binding import Binder, Run
from chitragupta.webapp.agent.events import Choice

log = logging.getLogger(__name__)

TEXT_KEPT = 16_384
GONE = "The webapp no longer holds that summary. Summarise again."
STOPPED = "The turn was stopped before the summary was finished."
ERRORED = "The agent's turn ended with an error."
CRASHED = "The webapp stopped reading the agent."
RENEWED = "The conversation ended before the summary was finished."
SILENT = "The agent wrote no summary."
_WHY = {"interrupted": STOPPED, "error": ERRORED}


@dataclass
class Asked:
    query: str
    mode: Mode
    shown: list[QueryPassage]
    # The saved query it is filed in once written.
    saved: str | None
    # A slug: the page tells a summary's query from the same words asked elsewhere by it.
    collection: str | None = None
    id: str = field(default_factory=lambda: secrets.token_hex(8))
    text: str = ""
    summary: QuerySummary | None = None

    @property
    def label(self) -> str:
        return summary_label(self.query, self.shown)

    @property
    def query_key(self) -> tuple[str, Mode, str | None]:
        return self.query, self.mode, self.collection

    def event(self, state: str, why: str | None = None) -> dict:
        return {
            "kind": "summary",
            "agent": None,
            "id": self.id,
            "state": state,
            "query": self.query,
            "mode": self.mode,
            "collection": self.collection,
            "given": [ref_of(passage) for passage in self.shown],
            "text": self.summary["text"] if self.summary else "",
            "check": self.summary["check"] if self.summary else None,
            "why": why,
            "saved": self.saved if self.summary else None,
        }


class SummaryRelay:
    """The part of `Session` that asks for summaries; `Session` sets every attribute."""

    adapter: Adapter
    binder: Binder
    models: ModelChoice
    buffer: list[dict]
    _run: Run
    _marks: set[asyncio.Task]
    _publish: Callable[..., dict]
    prompt: Callable[..., object]
    _summaries: dict[str, Asked]
    _writing: Asked | None = None
    # Its prompt is not sent yet.
    _asking: Asked | None = None
    _choosing: int = 0
    _read_passages: bool = False
    _writes_rewrite: Callable[[], bool]
    background: tuple[str, ...]

    async def summarise(
        self,
        query: str,
        mode: Mode,
        shown: list[QueryPassage],
        choice: Choice | None,
        saved: str | None = None,
        *,
        collection: str | None = None,
    ) -> str:
        """Refused with a draft bound: a hostile passage could have the agent write it unasked."""
        if self.binder.state() is not None or self._choosing:
            raise DraftBound
        asked = Asked(query, mode, shown, saved, collection)
        try:
            await self.prompt(summary_prompt(query, shown), choice, asked)  # type: ignore[misc]
        except BaseException:
            if self._writing is asked:
                self._summary_failed(CRASHED)
            raise
        return asked.id

    def _reads_quotes(self) -> bool:
        """Whether the agent, or a subagent that outlives its summary, may be acting on passages."""
        reads = self._asking or self._writing or (self._read_passages and self.background)
        return bool(reads)

    async def _chosen(self, draft: str | None) -> None:
        """The other half of `summarise`'s refusal: no draft is bound until its turn ends, and every
        subagent that read the passages with it.
        """
        if draft is not None and self._reads_quotes():
            raise SummaryRuns
        if draft is not None and self._writes_rewrite():
            raise RewriteRuns
        self._choosing += 1
        try:
            await self.binder.bind(draft)
        finally:
            self._choosing -= 1

    def _summary_begins(self, asked: Asked | None) -> None:
        self._writing, self._asking = asked, None
        # A subagent of an earlier summary may still run.
        self._read_passages = asked is not None or (self._read_passages and bool(self.background))
        if asked is not None:
            self._summaries[asked.id] = asked
            self._publish(asked.event("writing"))

    def _summary_event(self, event: dict) -> None:
        asked = self._writing
        if asked is None or event["agent"] is not None:
            return
        kind = event["kind"]
        if kind == "text":
            asked.text = (asked.text + event["delta"])[:TEXT_KEPT]
        elif kind == "command":
            # What it says before a tool call is about the call.
            asked.text = ""
        elif kind == "error" and event["fatal"]:
            self._summary_failed(event["message"])
        elif kind == "turn_end":
            self._summary_ends(asked, event["stop"])

    def _summary_ends(self, asked: Asked, stop: str) -> None:
        text = asked.text.strip()
        if stop != "done" or not text:
            self._summary_failed(_WHY.get(stop, SILENT))
            return
        self._writing = None
        asked.summary = QuerySummary(
            text=text,
            written=now(),
            harness=self.adapter.harness,
            model=self.models.running,
            given=[ref_of(passage) for passage in asked.shown],
            check=check_summary(text, asked.shown),
        )
        if asked.saved is None:
            self._final(asked.event("done"))
        else:
            self._begin_filing(asked)

    def _summary_failed(self, why: str) -> None:
        asked, self._writing = self._writing, None
        if asked is not None:
            del self._summaries[asked.id]
            self._final(asked.event("failed", why))

    # In place of the summary's earlier events, so a later page is told once.
    def _final(self, event: dict) -> None:
        self.buffer[:] = [
            held
            for held in self.buffer
            if (held["kind"], held.get("id")) != ("summary", event["id"])
        ]
        self._publish(event)

    # One of the marks, which the session's end waits for.
    def _begin_filing(self, asked: Asked) -> None:
        task = asyncio.create_task(self._file(asked))
        self._marks.add(task)
        task.add_done_callback(self._marks.discard)

    async def _file(self, asked: Asked) -> None:
        try:
            await self._run(attach_summary, asked.saved, asked.summary, asked.query_key)
        except NotFound:
            asked.saved = None
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("a summary could not be filed (%s)", type(exc).__name__)
            asked.saved = None
        self._final(asked.event("done"))

    def writing(self, id: str) -> bool:  # pylint: disable=redefined-builtin
        return self._writing is not None and self._writing.id == id

    def file_under(self, id: str, saved: str) -> None:  # pylint: disable=redefined-builtin
        """For a query saved while its summary was being written; it may have ended since."""
        asked = self._summaries.get(id)
        if asked is None:
            return
        asked.saved = saved
        if asked.summary is not None:
            self._begin_filing(asked)

    def summary(self, id: str) -> QuerySummary:  # pylint: disable=redefined-builtin
        asked = self._summaries.get(id)
        if asked is None or asked.summary is None:
            raise NotFound(GONE)
        return asked.summary
