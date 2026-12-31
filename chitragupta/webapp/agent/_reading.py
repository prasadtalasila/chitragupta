"""A read-through under way, told to the page from the agent's own commands: no harness says that a
skill started or that a subagent ended.
"""

import logging
import os
import secrets
from collections.abc import Callable
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.clock import utc_instant
from chitragupta.core.policy import cards, reading, sequence
from chitragupta.core.policy.actions import Decision, Layout
from chitragupta.core.draft.dossier import READER_JSON
from chitragupta.core.review.handoff import discard
from chitragupta.core.review.reader.saved import saved_since
from chitragupta.webapp.agent._page_stream import Page
from chitragupta.webapp.agent._reading_state import REFUSED, Reader, Reading, heard, reason_of
from chitragupta.webapp.agent._session_kit import NoReading, Saving
from chitragupta.webapp.agent._tasks import Tasks
from chitragupta.webapp.agent.adapter import ApprovalRequest
from chitragupta.webapp.agent.draft_binding import Run
from chitragupta.webapp.agent.scope_files import ScopeFile

log = logging.getLogger(__name__)

DRAFTS = "content/drafts"

# What the skill gives its reader first. The conversation asked may run the same commands to look at
# a card, so only one that opened this reads by itself.
INSTRUCTIONS = "reader-read-through/references/reading.md"
CANCELLED = "Cancelled. Nothing was saved."
UNSAVED = "the command that saves findings saved none."
SILENT = "the agent ended first."
STOPPED = "the request was stopped."
ERRORED = "the agent's turn ended with an error."
CRASHED = "the webapp stopped reading the agent."
RENEWED = "the conversation ended."
UNKNOWN = "The report could not be read, so whether the findings were saved is not known."
_WHY = {"interrupted": STOPPED, "error": ERRORED}


class Readings:
    def __init__(
        self,
        run: Run,
        tasks: Tasks,
        page: Page,
        scope_file: ScopeFile,
        layout: Layout,
        closing: Callable[[], bool],
    ) -> None:
        self._run, self._tasks, self._page = run, tasks, page
        self._scope_file, self._layout, self._closing = scope_file, layout, closing
        self._readings: dict[str, Reading] = {}
        # The conversation itself is the reader, in the request that runs.
        self._reads_itself = False
        # What the running request read, for its tokens.
        self.draft: str | None = None

    def may_cancel(self, id: str) -> None:  # pylint: disable=redefined-builtin
        found = self._readings.get(id)
        if found is None:
            raise NoReading
        if found.state == "saving":
            raise Saving

    def stop(self) -> None:
        """What is being saved is left to be saved: it takes seconds."""
        for each in self._live():
            if each.state == "reading":
                each.stopping = True
                self._tell_reading(each)

    def _live(self) -> list[Reading]:
        return [each for each in self._readings.values() if each.over is None]

    def refused(self, request: ApprovalRequest) -> Decision | None:
        if any(r.stopping and request.agent in r.readers for r in self._readings.values()):
            return Decision("deny", "cancelled", message=cards.MESSAGES["cancelled"])
        return None

    def follow(self) -> None:
        """What the scope lets be saved unasked: a reading whose line the page can show."""
        shown = self._page.subscriber is not None
        followed = {
            (each.draft, each.card)
            for each in self._live()
            if not each.stopping and (shown or (each.shown and each.state == "saving"))
        }
        try:
            self._scope_file.follow(followed)
        except OSError as exc:
            log.warning("a reading could not be let save (%s)", type(exc).__name__)

    # A new request empties what a page opened later is told.
    def begins(self) -> None:
        self._reads_itself, self.draft = False, None
        for each in self._readings.values():
            self._page.publish(each.event())

    def _tell_reading(self, found: Reading) -> None:
        self.follow()
        if found.state != found.told:
            found.told = found.state
            self._page.replace(found.event())

    def heard(self, event: dict, background: tuple[str, ...], *, idle: bool) -> None:
        kind = event["kind"]
        if kind == "command":
            self._reading_command(event, listed=event["agent"] in background)
        elif kind == "result":
            self._reading_result(event)
        elif kind == "turn_end" and idle:
            self.end(_WHY.get(event["stop"], ""))
        elif kind == "error" and event["fatal"]:
            self.end(event["message"], drops=True)

    def _reading_command(self, event: dict, *, listed: bool) -> None:
        agent, line = event["agent"], event["subject"]
        self._reads_itself |= agent is None and INSTRUCTIONS in line
        for found in heard(line, self._layout):
            known = [r for r in self._live() if (r.draft, r.card) == (found.draft, found.card)]
            if found.prints:
                self._begun(found, known, agent, Reader(event["call"], listed=listed))
            for each in () if found.prints else known:
                reader = each.readers.setdefault(agent, Reader(event["call"], listed=listed))
                self._saves(each, reader, event["call"], sequence.split(line) is None)
        # A write names its files, from the root where they are inside it.
        written = {os.path.normpath(self._layout.root / name) for name in line.split(", ")}
        for each in self._live():
            if agent in each.readers and self._handoff(each) in written:
                each.readers[agent].wrote = True

    def _handoff(self, found: Reading) -> str:
        below = Path(found.draft).relative_to(DRAFTS).with_suffix("")
        return os.path.normpath(self._layout.dossiers / below / READER_JSON)

    def _begun(
        self, found: reading.Asked, known: list[Reading], agent: str | None, reader: Reader
    ) -> None:
        if agent is None and not self._reads_itself:
            return
        if not known:
            begun = Reading(found.draft, found.card, secrets.token_hex(8), utc_instant())
            self._readings[begun.id], self.draft = begun, found.draft
            known = [begun]
        for each in known:
            each.readers.setdefault(agent, reader)
            self._tell_reading(each)

    def _saves(self, found: Reading, reader: Reader, call: str, alone: bool) -> None:
        if found.stopping:
            return
        reader.call, reader.alone, reader.since = call, alone, utc_instant()
        reader.saving, reader.answered, reader.done = True, False, False
        found.shown = self._page.subscriber is not None
        self._tell_reading(found)

    def _reading_result(self, event: dict) -> None:
        for each in self._live():
            for reader in [r for r in each.readers.values() if r.call == event["call"]]:
                reader.call = ""
                if not event["ok"]:
                    reader.why = reason_of(event["output"]) if reader.alone else REFUSED
                    # Its first command refused, it is told to stop.
                    reader.gone = not (reader.saving or each.stopping)
                reader.answered = reader.saving
                self._work(each)

    def subagents(self, tasks: tuple[str, ...], *, idle: bool) -> None:
        for each in self._live():
            for agent, reader in each.readers.items():
                reader.gone |= reader.listed and agent not in tasks
                reader.listed |= agent in tasks
            self._work(each)
        if idle:
            self.end("")

    def end(self, why: str, drops: bool = False) -> None:
        for each in self._live():
            each.over, each.drops = why, drops or self._closing()
            self._work(each)
        self.follow()

    # One of the marks, which the session's end waits for.
    def _work(self, found: Reading) -> None:
        answered = any(each.answered for each in found.readers.values())
        if found.working or not (answered or found.ended):
            return
        found.working = True
        self._tasks.start(self._worked(found))

    # What it hears while the report is looked up is dealt with before it ends.
    async def _worked(self, found: Reading) -> None:
        while answered := [each for each in found.readers.values() if each.answered]:
            for reader in answered:
                reader.answered = False
                saved = await self._saved(found, reader.since)
                # Unless it began to save again meanwhile.
                if not reader.call:
                    reader.saving, reader.done = False, saved is not None
                    reader.why = "" if reader.done else reader.why or UNSAVED
        if found.ended:
            return await self._end_reading(found)
        found.working = False
        self._tell_reading(found)
        return None

    # The report itself is read: anything can print what the command prints.
    async def _saved(self, found: Reading, since: str) -> tuple[str, int] | None:
        path = config.PROJECT_ROOT / found.draft
        try:
            return await self._run(saved_since, path, found.card, since)
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("a reader report could not be read (%s)", type(exc).__name__)
            return UNKNOWN, 0

    async def _end_reading(self, found: Reading) -> None:
        found.over = found.over or ""
        readers = found.readers.values()
        saved = await self._saved(found, found.started)
        if found.stopping or found.drops:
            await self._take_away(found, any(each.wrote for each in readers))
        del self._readings[found.id]
        self.follow()
        why = found.over or next((each.why for each in readers if each.why), "") or SILENT
        if saved is not None:
            found.told = "failed" if saved[0] == UNKNOWN else "done"
            short = sum(not each.done for each in readers)
            some = f" {short} of {len(readers)} readers saved nothing."
            says = saved[0] + (some if found.told == "done" and 0 < short < len(readers) else "")
        else:
            found.told = "cancelled" if found.stopping else "failed"
            says = CANCELLED if found.stopping else f"Nothing was saved: {why}"
        self._page.replace(found.event(says, saved[1] if saved else None))

    async def _take_away(self, found: Reading, sure: bool) -> None:
        """What a reader wrote before it was stopped, which a later run would take in."""
        path = config.PROJECT_ROOT / found.draft
        try:
            await self._run(discard, path, READER_JSON, found.started, found.card, sure)
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("a stopped reader's hand-over was left (%s)", type(exc).__name__)
