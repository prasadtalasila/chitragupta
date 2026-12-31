"""An agent's comments on a section, from `review feedback`'s output to the page. Anything can print
that shape, so every comment is checked again here before the page is told. Nothing is kept for a
replay: a comment the person discarded would come back with it.
"""

import json
import logging
import re
from collections.abc import Iterator
from pathlib import Path

from chitragupta.core.draft import authorship
from chitragupta.core.policy.scope import draft_problem
from chitragupta.core.refusals import Refusal
from chitragupta.core.review import feedback
from chitragupta.webapp._paths import DRAFTS, confined, unlinked
from chitragupta.webapp.agent._page_stream import Page
from chitragupta.webapp.agent._tasks import Tasks
from chitragupta.webapp.agent._turn_marks import where
from chitragupta.webapp.agent.adapter import Adapter
from chitragupta.webapp.agent.draft_binding import Run

log = logging.getLogger(__name__)

VERB = feedback.INVOCATION.verb
_OPENS = re.compile(r"^\{", re.MULTILINE)


def _documents(output: str) -> Iterator[dict]:
    decoder = json.JSONDecoder()
    for start in _OPENS.finditer(output):
        try:
            found, _ = decoder.raw_decode(output, start.start())
        except ValueError:
            continue
        if found.get("verb") == VERB:
            yield found


def _draft(named: object) -> Path | None:
    if not isinstance(named, str) or draft_problem(named):
        return None
    path = confined(named, "draft", DRAFTS)
    unlinked(path, "draft")
    return Path(path)


def _shown(document: dict, where: tuple[str, str]) -> dict | None:
    draft, section = _draft(document.get("draft")), document.get("section")
    if draft is None or not draft.is_file():
        return None
    line = document.get("section_line")
    raw = {"section": section, "line": line, "comments": document.get("comments")}
    found = feedback.check(draft, feedback.asked_of(raw), document.get("ground") is True)
    if not found.comments:
        return None
    return {
        "draft": document["draft"],
        "section": section,
        "comments": found.comments,
        "run": authorship.run_now(draft, where),
    }


def rechecked(output: str, where: tuple[str, str]) -> dict | None:
    document = next(_documents(output), None)
    try:
        return None if document is None else _shown(document, where)
    except Refusal:
        return None


class Feedback:
    def __init__(self, run: Run, tasks: Tasks, page: Page) -> None:
        self._run, self._tasks, self._page = run, tasks, page
        self._calls: set[str] = set()

    def heard(self, event: dict, adapter: Adapter) -> None:
        if event["kind"] == "command" and VERB in event["subject"]:
            self._calls.add(event["call"])
        elif event["kind"] == "result" and event["call"] in self._calls:
            self._calls.discard(event["call"])
            if event["ok"]:
                self._tasks.start(self._tell(event["output"], adapter))

    async def _tell(self, output: str, adapter: Adapter) -> None:
        harness, session = where(adapter)
        try:
            found = await self._run(rechecked, output, (harness, session or ""))
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("feedback could not be shown (%s)", type(exc).__name__)
            return
        if found is not None:
            self._page.publish({"kind": "feedback", "agent": None, **found}, keep=False)
