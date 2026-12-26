"""The job runner: a `corpus sync`, `enrich` or `draft book assemble` child the server starts and
owns. Two lanes, one job each: a sync or enrich, and an assembly. The work, the writer lock and the
models live in the child. It runs on the event loop, never on the core executor, so no read waits
behind a job.
"""

import asyncio
import contextlib
import os
import sys
from asyncio.subprocess import Process
from collections.abc import Callable
from pathlib import Path

import chitragupta
from chitragupta.core import config
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.webapp._jobs_buffer import Reader, encode
from chitragupta.webapp._jobs_events import Lane, Verb
from chitragupta.webapp._jobs_job import Job
from chitragupta.webapp._jobs_process import Group, platform_group

LANES: dict[Verb, Lane] = {
    "corpus sync": "sync",
    "enrich": "sync",
    "draft book assemble": "assemble",
}
BUSY: dict[Lane, str] = {
    "sync": "A sync or enrich is already running in this webapp.",
    "assemble": "An assembly is already running in this webapp.",
}
STOPPING = "The webapp is stopping; start the job again once it is back."
UNKNOWN = "No job with that id in this webapp."

ENTRIES = {
    "corpus sync": ("chitragupta.corpus", "sync"),
    "enrich": ("chitragupta.enrich",),
    "draft book assemble": ("chitragupta.draft", "book", "assemble"),
}
# asyncio's default of 64 KiB raises on a long result line.
LINE_LIMIT = 16 * 1024 * 1024
STDERR_BYTES = 64 * 1024
# Seconds from the interrupt to the terminate, then to the kill.
GRACES = (10.0, 5.0)
# How long a child's pipes may stay open after it exits: a process it left behind holds them.
DRAIN = 5.0
POLL = 0.1
# A webapp started from an agent's shell must not log its jobs as that agent's runs.
AGENT_SESSION = ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "OPENCODE")


def command_for(verb: Verb, options: list[str]) -> list[str]:
    # -P: the working directory never shadows the package the server runs.
    return [sys.executable, "-P", "-m", *ENTRIES[verb], "--json", *options]


def environment() -> dict[str, str]:
    package = str(Path(chitragupta.__file__).resolve().parent.parent)
    found = {**os.environ, "CHITRAGUPTA_PROJECT": str(config.PROJECT_ROOT)}
    found["PYTHONPATH"] = os.pathsep.join(filter(None, (package, os.environ.get("PYTHONPATH"))))
    for name in AGENT_SESSION:
        found.pop(name, None)
    return found


class JobRunner:
    def __init__(
        self,
        group: Group | None = None,
        graces: tuple[float, float] = GRACES,
        drain: float = DRAIN,
        poll: float = POLL,
    ) -> None:
        self._group = group or platform_group()
        self._graces, self._drain, self._poll = graces, drain, poll
        self.slots: dict[Lane, Job] = {}
        self.stopping = False
        # Called with the lane before a job's child starts.
        self.before: Callable[[Lane], None] = lambda _lane: None
        self._starting: set[Lane] = set()
        self._watchers: set[asyncio.Task] = set()

    @property
    def current(self) -> Job | None:
        return self.slots.get("sync")

    async def start(self, verb: Verb, argv: list[str], subject: str | None = None) -> Job:
        lane = LANES[verb]
        if self.stopping:
            raise Conflict(STOPPING)
        held = self.slots.get(lane)
        if lane in self._starting or (held is not None and held.state != "ended"):
            raise Conflict(BUSY[lane])
        self.before(lane)
        self._starting.add(lane)
        try:
            process = await asyncio.create_subprocess_exec(
                *argv,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=environment(),
                limit=LINE_LIMIT,
                **self._group.spawn(),
            )
        finally:
            self._starting.discard(lane)
        self._group.adopt(process.pid)
        self.slots[lane] = job = Job(verb, process, subject)
        watcher = asyncio.create_task(self._watch(job))
        self._watchers.add(watcher)
        watcher.add_done_callback(self._watchers.discard)
        return job

    def job(self, job_id: str) -> Job:
        found = next((each for each in self.slots.values() if each.id == job_id), None)
        if found is None:
            raise NotFound(UNKNOWN)
        return found

    def attach(self, job: Job, after: int) -> Reader:
        if not self.stopping:
            return job.attach(after)
        reader = Reader()
        reader.close(encode({"kind": "closed", "why": "server_stopping"}))
        return reader

    def cancel(self, job: Job) -> bool:
        if job.state == "ended":
            return False
        if job.stopper is None:
            job.state = "cancelling"
            job.announce()
            job.stopper = asyncio.create_task(self._escalate(job))
        return True

    async def _escalate(self, job: Job) -> None:
        for step, grace in zip(("interrupt", "terminate", "kill"), (*self._graces, 0.0)):
            if job.process.returncode is not None:
                return
            job.killed = job.killed or step in self._group.KILLS
            getattr(self._group, step)(job.process.pid)
            await self._exited(job.process, grace)

    async def _exited(self, process: Process, timeout: float | None) -> None:
        # Not `process.wait()`: it also waits for the pipes, which a worker left behind holds.
        deadline = None if timeout is None else asyncio.get_running_loop().time() + timeout
        while process.returncode is None:
            if deadline is not None and asyncio.get_running_loop().time() >= deadline:
                return
            await asyncio.sleep(self._poll)

    async def _watch(self, job: Job) -> None:
        reading = asyncio.gather(self._relay(job), self._drain_stderr(job))
        await self._exited(job.process, None)
        # A member the child left behind would hold the pipes, and a pool worker its GPU.
        self._group.reap(job.process.pid)
        _, pending = await asyncio.wait({reading}, timeout=self._drain)
        if pending:
            reading.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await reading
        job.finish(job.process.returncode)

    @staticmethod
    async def _relay(job: Job) -> None:
        while True:
            try:
                raw = await job.process.stdout.readline()
            except ValueError:
                raw = b"a line longer than the relay's limit was dropped"
            if not raw:
                return
            job.take(raw)

    @staticmethod
    async def _drain_stderr(job: Job) -> None:
        while chunk := await job.process.stderr.read(STDERR_BYTES):
            job.stderr = (job.stderr + chunk)[-STDERR_BYTES:]

    async def stop_all(self) -> None:
        """The server's `on_stopping` callback."""
        self.stopping = True
        closing = encode({"kind": "closed", "why": "server_stopping"})
        waiting = []
        for job in self.slots.values():
            for reader in job.readers:
                reader.close(closing)
            job.readers.clear()
            if self.cancel(job):
                waiting.append(job.ended.wait())
        await asyncio.gather(*waiting)

    def kill_all(self) -> None:
        for job in self.slots.values():
            if job.process.returncode is None:
                job.killed = True
                self._group.kill(job.process.pid)
            elif job.state != "ended":
                self._group.reap(job.process.pid)
