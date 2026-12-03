"""Gates the bound draft whenever its bytes change: at each boundary the
session reports, and on a slow poll that catches a write by any route. At
most one gate runs; changes while it runs cost one more, not one each."""

import asyncio
import contextlib
import hashlib
import logging
import os
from collections.abc import Awaitable, Callable
from pathlib import Path

from chitragupta.core.draft.citation_gate import build_gate, gate_verdict
from chitragupta.core.policy.scope import READ
from chitragupta.core.refusals import Refusal
from chitragupta.webapp.agent.events import GateOutcome, Trigger

log = logging.getLogger(__name__)

POLL = 2.0

Gate = Callable[[], Awaitable[GateOutcome]]
Report = Callable[[Trigger, str | None, GateOutcome], None]
Stat = Callable[[Path], os.stat_result]
Sleep = Callable[[float], Awaitable[object]]


def gate(root: Path, draft: str) -> GateOutcome:
    """`draft gate` on one draft, as its verdict, each file named relative to
    `root` as `draft` is; a refusal is a failure."""
    try:
        payload = build_gate([str(root / draft)], write_scope=READ)
    except Refusal as exc:
        return GateOutcome(
            verdict=exc.exit_code, ok=False, files=[], problem=str(exc), notes=list(exc.notes)
        )
    verdict = gate_verdict(payload)
    return GateOutcome(
        verdict=verdict,
        ok=verdict == 0,
        files=[{**file, "path": _relative(file["path"], root)} for file in payload["files"]],
        problem=payload["problem"],
        notes=payload["notes"],
    )


def _relative(path: str, root: Path) -> str:
    return Path(path).relative_to(root).as_posix()


def unrun(exc: Exception) -> GateOutcome:
    problem = f"The webapp could not run the gate ({type(exc).__name__}: {exc})."
    return GateOutcome(verdict=2, ok=False, files=[], problem=problem, notes=[])


class DraftWatch:
    def __init__(
        self,
        path: Path,
        run_gate: Gate,
        report: Report,
        *,
        stat: Stat = os.stat,
        sleep: Sleep = asyncio.sleep,
        interval: float = POLL,
    ) -> None:
        self._path, self._run_gate, self._report = path, run_gate, report
        self._stat, self._sleep, self._interval = stat, sleep, interval
        self._seen: tuple[int, int] | None = None
        self._gated: str | None = None
        self._again: tuple[Trigger, str | None] | None = None
        self._running: asyncio.Task | None = None
        self._polling: asyncio.Task | None = None

    def start(self, trigger: Trigger) -> None:
        """Gates the draft as it stands, then polls."""
        self._seen = self._gated = None
        self.check(trigger)
        if self._polling is None:
            self._polling = asyncio.create_task(self._poll())

    def check(self, trigger: Trigger, call: str | None = None) -> None:
        if self._running is not None:
            # The first boundary after a change names the call that made it.
            self._again = self._again or (trigger, call)
            return
        digest = self._changed()
        if digest is not None:
            self._gated = digest
            self._running = asyncio.create_task(self._gate(trigger, call))

    async def stop(self) -> None:
        for task in (self._polling, self._running):
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
        self._polling = self._running = None

    def _changed(self) -> str | None:
        # A missing or unreadable draft is not gated; when it appears, it is.
        try:
            info = self._stat(self._path)
            mark = (info.st_mtime_ns, info.st_size)
            if mark == self._seen:
                return None
            digest = hashlib.sha256(self._path.read_bytes()).hexdigest()
        except OSError:
            self._seen = None
            return None
        self._seen = mark
        return None if digest == self._gated else digest

    async def _gate(self, trigger: Trigger, call: str | None) -> None:
        try:
            outcome = await self._run_gate()
        # Fail closed: a gate that could not run is a failure the person sees.
        except Exception as exc:
            log.exception("the draft gate could not run")
            outcome = unrun(exc)
        self._running = None
        self._report(trigger, call, outcome)
        if self._again is not None:
            again, self._again = self._again, None
            self.check(*again)

    async def _poll(self) -> None:
        while True:
            await self._sleep(self._interval)
            self.check("poll")
