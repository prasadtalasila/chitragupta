"""An agent's comments on a section, from `review feedback`'s output to the page.

What a command printed is the agent's word: anything can print that shape. So
every comment is checked again here, by the command's own check, before the page
is told. The page is told once and nothing is kept for a replay, since a comment
the person discarded would come back with it.
"""

import asyncio
import json
import logging
import re
from collections.abc import Callable, Iterator
from pathlib import Path

from chitragupta.core.draft import authorship
from chitragupta.core.policy.scope import draft_problem
from chitragupta.core.refusals import Refusal
from chitragupta.core.review import feedback
from chitragupta.webapp._paths import DRAFTS, confined, unlinked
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
    found = feedback.check(draft, feedback.asked_of(raw))
    if not found.comments:
        return None
    return {
        "draft": document["draft"],
        "section": section,
        "comments": found.comments,
        "run": authorship.run_now(draft, where),
    }


def rechecked(output: str, where: tuple[str, str]) -> dict | None:
    """What the page may show of `output`, or None."""
    document = next(_documents(output), None)
    try:
        return None if document is None else _shown(document, where)
    except Refusal:
        return None


class FeedbackRelay:
    """The part of `Session` that relays feedback; `Session` sets every attribute."""

    _run: Run
    _marks: set[asyncio.Task]
    _feedback_calls: set[str]
    _where: Callable[[], tuple[str, str | None]]
    _publish: Callable[..., dict]

    # Its task is one of the marks, which the session's end waits for.
    def _relay(self, event: dict) -> None:
        """Hears each command and its result: only the command's own output is taken."""
        if event["kind"] == "command" and VERB in event["subject"]:
            self._feedback_calls.add(event["call"])
        elif event["kind"] == "result" and event["call"] in self._feedback_calls:
            self._feedback_calls.discard(event["call"])
            if not event["ok"]:
                return
            task = asyncio.create_task(self._tell(event["output"]))
            self._marks.add(task)
            task.add_done_callback(self._marks.discard)

    async def _tell(self, output: str) -> None:
        harness, session = self._where()
        try:
            found = await self._run(rechecked, output, (harness, session or ""))
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("feedback could not be shown (%s)", type(exc).__name__)
            return
        if found is not None:
            event = {"kind": "feedback", "agent": None, **found}
            self._publish(event, keep=False)
