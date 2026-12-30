"""A read-through under way, told to the page from the agent's own commands: no harness says that a
skill started or that a subagent ended.
"""

import asyncio
import logging
import re
import secrets
from collections.abc import Callable, Coroutine, Iterable
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.clock import utc_now
from chitragupta.core.policy import cards, draft_paths, lines, rows, spelling
from chitragupta.core.policy.actions import Decision, Layout
from chitragupta.core.refusals import NotFound
from chitragupta.core.draft.dossier import READER_JSON
from chitragupta.core.review.handoff import discard
from chitragupta.core.review.reader import build_reader, counts
from chitragupta.webapp.agent._rewrite import RewriteRelay
from chitragupta.webapp.agent._rewrite_rounds import Round
from chitragupta.webapp.agent._session_kit import NoReading, Saving
from chitragupta.webapp.agent._summary import Asked
from chitragupta.webapp.agent.adapter import ApprovalRequest

log = logging.getLogger(__name__)

VERB = "review reader"
# What the skill gives its reader first. The conversation asked may run the same commands to look at
# a card, so only one that opened this reads by itself.
INSTRUCTIONS = "reader-read-through/references/reading.md"
CANCELLED = "Cancelled. Nothing was saved."
NOT_HANDED = "the agent handed no findings over."
REFUSED = "the command that saves them was refused."
SILENT = "the agent ended without handing its findings over."
STOPPED = "the request was stopped."
ERRORED = "the agent's turn ended with an error."
CRASHED = "the webapp stopped reading the agent."
UNKNOWN = "The report could not be read, so whether the findings were saved is not known."
_WHY = {"interrupted": STOPPED, "error": ERRORED}
_FLAGS = ("--alone", "--brief", "--json")
_OPTIONS = {**dict.fromkeys(_FLAGS, "flag"), **dict.fromkeys(("--card", "--formats"), "once")}
MAX_WHY = 300
_EXIT = re.compile(r"Exit code \d+")


@dataclass
class Reading:
    draft: str
    card: str
    agent: str | None
    call: str
    id: str
    started: str
    state: str = "reading"
    # Why nothing was saved so far; the reader may still mend its hand-over.
    why: str = ""
    # A harness's list of background work named its agent.
    listed: bool = False
    # The request is over, for this reason, and the report is still being looked at.
    over: str | None = None
    looking: bool = False

    def event(self, says: str | None) -> dict:
        shown = {name: getattr(self, name) for name in ("id", "draft", "card", "started", "state")}
        return {"kind": "reading", "agent": None, **shown, "says": says}


def heard(line: str, layout: Layout) -> tuple[str, str, bool] | None:
    """The draft, the card and whether it only prints; None for any line but one plain command."""
    words = lines.command(spelling.untrailed(line) or line)
    entry = lines.entry(words) if words else None
    if entry is None or rows.ENTRIES[entry] != VERB:
        return None
    parsed = cards.parsed(words[len(entry) :], _OPTIONS)
    if parsed is None or len(parsed[0]) != 1 or not parsed[1].get("--card"):
        return None
    draft = draft_paths.draft_named(layout.roots, draft_paths.real(layout.root / parsed[0][0]))
    return None if draft is None else (draft, parsed[1]["--card"], "--brief" in parsed[1])


def outcome(draft: Path, card: str, since: str) -> str | None:
    try:
        report = build_reader(draft)
    except NotFound:
        return None
    here = (state for state in report["states"] if state["card"] == card)
    state = next(here, None)
    if state is None or (state["latest"] or "") < since:
        return None
    changed = " The draft changed meanwhile." if state["why"] == "draft" else ""
    return f"Saved: {counts(card, report)}.{changed}"


def _reason(output: str) -> str:
    said = (line.strip().removeprefix("[error] ") for line in output.splitlines())
    # Claude Code puts the exit code first.
    return next((line for line in said if line and not _EXIT.fullmatch(line)), REFUSED)[:MAX_WHY]


class ReadingRelay(RewriteRelay):
    """The part of `Session` that follows a reading; `Session` sets every attribute."""

    layout: Layout
    running: bool
    _final: Callable[[dict], None]
    interrupt: Callable[[], Coroutine]
    _readings: dict[str, Reading]
    # The conversation itself is the reader, in the request that runs.
    _reads_itself: bool = False
    # What the running request read, for its tokens.
    _read_draft: str | None = None

    async def cancel_reading(self, id: str) -> None:  # pylint: disable=redefined-builtin
        found = self._readings.get(id)
        if found is None:
            raise NoReading
        if found.state == "saving":
            raise Saving
        await self.interrupt()

    def _stop_readings(self) -> None:
        """What is being saved is left to be saved: it takes seconds."""
        for reading in self._readings.values():
            if reading.state == "reading":
                self._tell_reading(reading, "stopping")

    def _tools_refused(self, request: ApprovalRequest) -> Decision | None:
        stopping = {r.agent for r in self._readings.values() if r.state == "stopping"}
        if request.agent in stopping:
            return Decision("deny", "cancelled", message=cards.MESSAGES["cancelled"])
        return super()._tools_refused(request)

    # A new request empties what a page opened later is told.
    def _begins(self, asked: Asked | Round | None) -> None:
        super()._begins(asked)
        self._reads_itself, self._read_draft = False, None
        for reading in self._readings.values():
            self._publish(reading.event(None))

    def _tell_reading(self, reading: Reading, state: str, says: str | None = None) -> None:
        reading.state = state
        if state in ("done", "failed", "cancelled"):
            del self._readings[reading.id]
        self._final(reading.event(says))

    def _asked_event(self, event: dict) -> None:
        super()._asked_event(event)
        kind = event["kind"]
        if kind == "command":
            self._reading_command(event)
        elif kind == "result":
            self._reading_result(event)
        elif kind == "turn_end":
            self._readings_over(_WHY.get(event["stop"], ""))
        elif kind == "error" and event["fatal"]:
            self._readings_lost(event["message"])

    def _reading_command(self, event: dict) -> None:
        agent, line = event["agent"], event["subject"]
        self._reads_itself |= agent is None and INSTRUCTIONS in line
        found = heard(line, self.layout)
        if found is None:
            return
        draft, card, prints = found
        known = [r for r in self._readings.values() if (r.draft, r.card) == (draft, card)]
        if not prints:
            for reading in (r for r in known if r.state == "reading"):
                reading.call = event["call"]
                self._tell_reading(reading, "saving")
        elif not known and (agent is not None or self._reads_itself):
            reading = Reading(draft, card, agent, event["call"], secrets.token_hex(8), utc_now())
            reading.listed = agent in self.background
            self._readings[reading.id], self._read_draft = reading, draft
            self._tell_reading(reading, "reading")

    def _reading_result(self, event: dict) -> None:
        for reading in [r for r in self._readings.values() if r.call == event["call"]]:
            reading.call = ""
            if not event["ok"]:
                reading.why = _reason(event["output"])
            if reading.state == "saving":
                self._once_only(reading, self._looked)
            elif not event["ok"] and reading.state == "reading":
                self._failed(reading, reading.why)

    def _over(self) -> bool:
        return not self.running and not self.background

    def _readings_over(self, why: str) -> None:
        if self._over():
            self._end_readings(list(self._readings.values()), why)

    def _subagents(self, tasks: tuple[str, ...]) -> None:
        super()._subagents(tasks)
        ended = [r for r in self._readings.values() if r.listed and r.agent not in tasks]
        for reading in self._readings.values():
            reading.listed |= reading.agent in tasks
        self._end_readings(list(self._readings.values()) if self._over() else ended, "")

    def _readings_lost(self, why: str) -> None:
        self._end_readings(list(self._readings.values()), why)

    def _end_readings(self, readings: Iterable[Reading], why: str) -> None:
        for reading in readings:
            if reading.state == "stopping":
                self._once_only(reading, self._take_away)
            elif reading.state == "saving":
                reading.over = why or reading.why or SILENT
                self._once_only(reading, self._looked)
            else:
                self._failed(reading, reading.why or why or SILENT)

    def _failed(self, reading: Reading, why: str) -> None:
        self._tell_reading(reading, "failed", f"Nothing was saved: {why}")

    # One of the marks, which the session's end waits for.
    def _once_only(self, reading: Reading, work: Callable[[Reading], Coroutine]) -> None:
        if reading.looking:
            return
        reading.looking = True
        task = asyncio.create_task(work(reading))
        self._marks.add(task)
        task.add_done_callback(self._marks.discard)

    # The report itself is read: anything can print what the command prints.
    async def _looked(self, reading: Reading) -> None:
        path = config.PROJECT_ROOT / reading.draft
        try:
            says = await self._run(outcome, path, reading.card, reading.started)
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("a reader report could not be read (%s)", type(exc).__name__)
            self._tell_reading(reading, "failed", UNKNOWN)
            return
        reading.looking = False
        if says is not None:
            self._tell_reading(reading, "done", says)
        elif reading.over is not None:
            self._failed(reading, reading.over)
        else:
            reading.why = reading.why or NOT_HANDED
            self._tell_reading(reading, "reading")

    async def _take_away(self, reading: Reading) -> None:
        """What the reader wrote before it was cancelled, which a later run would take in."""
        try:
            await self._run(
                discard, config.PROJECT_ROOT / reading.draft, READER_JSON, reading.started
            )
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            log.warning("a cancelled hand-over was left (%s)", type(exc).__name__)
        self._tell_reading(reading, "cancelled", CANCELLED)
