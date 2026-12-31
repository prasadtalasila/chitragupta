"""A summary the page asks the agent for: the server sends the prompt, keeps the reply's text,
checks it and files it. The page never sends a summary's text, so what is saved is what the agent
wrote.
"""

import logging
import secrets
from dataclasses import dataclass, field

from chitragupta.core.draft.query._passages import Mode, QueryPassage, ref_of
from chitragupta.core.draft.query._store import QuerySummary, attach_summary, now
from chitragupta.core.draft.query._summary import (
    DEFAULT_WORDS,
    check_summary,
    summary_label,
    summary_prompt,
)
from chitragupta.core.refusals import NotFound
from chitragupta.webapp.agent._page_stream import Page
from chitragupta.webapp.agent._tasks import Tasks
from chitragupta.webapp.agent.draft_binding import Run
from chitragupta.webapp.agent.events import Harness

log = logging.getLogger(__name__)

# Of the reply to a summary or a rewrite.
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
    words: int = DEFAULT_WORDS
    id: str = field(default_factory=lambda: secrets.token_hex(8))
    text: str = ""
    summary: QuerySummary | None = None

    @property
    def label(self) -> str:
        return summary_label(self.query, self.shown)

    @property
    def prompt(self) -> str:
        return summary_prompt(self.query, self.shown, self.words)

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


class Summaries:
    def __init__(self, run: Run, tasks: Tasks, page: Page) -> None:
        self._run, self._tasks, self._page = run, tasks, page
        self._summaries: dict[str, Asked] = {}

    def renew(self) -> None:
        self._summaries.clear()

    def begins(self, asked: Asked) -> None:
        self._summaries[asked.id] = asked
        self._page.publish(asked.event("writing"))

    def ends(self, asked: Asked, stop: str, *, harness: Harness, model: str | None) -> None:
        text = asked.text.strip()
        if stop != "done" or not text:
            self.failed(asked, _WHY.get(stop, SILENT))
            return
        asked.summary = QuerySummary(
            text=text,
            written=now(),
            harness=harness,
            model=model,
            given=[ref_of(passage) for passage in asked.shown],
            check=check_summary(text, asked.shown, asked.words),
        )
        if asked.saved is None:
            self._page.replace(asked.event("done"))
        else:
            self._tasks.start(self._file(asked))

    def failed(self, asked: Asked, why: str) -> None:
        del self._summaries[asked.id]
        self._page.replace(asked.event("failed", why))

    async def _file(self, asked: Asked) -> None:
        try:
            await self._run(attach_summary, asked.saved, asked.summary, asked.query_key)
        except NotFound:
            asked.saved = None
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("a summary could not be filed (%s)", type(exc).__name__)
            asked.saved = None
        self._page.replace(asked.event("done"))

    def file_under(self, id: str, saved: str) -> None:  # pylint: disable=redefined-builtin
        """For a query saved while its summary was being written; it may have ended since."""
        asked = self._summaries.get(id)
        if asked is None:
            return
        asked.saved = saved
        if asked.summary is not None:
            self._tasks.start(self._file(asked))

    def summary(self, id: str) -> QuerySummary:  # pylint: disable=redefined-builtin
        asked = self._summaries.get(id)
        if asked is None or asked.summary is None:
            raise NotFound(GONE)
        return asked.summary
