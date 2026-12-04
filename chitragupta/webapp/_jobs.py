"""The one-slot job runner (#1271): a `corpus sync` or `enrich` child the
server starts and owns, its lines relayed to any number of readers. The
server keeps bookkeeping only; the work, the writer lock and the models
live in the child. It runs on the event loop and never on the core
executor, so no read waits behind a job."""

import asyncio
import contextlib
import json
import os
import secrets
import sys
from datetime import UTC, datetime
from asyncio.subprocess import Process
from pathlib import Path

import chitragupta
from chitragupta.core import config
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.webapp._jobs_buffer import TERMINAL, Buffer, Line, Reader, encode
from chitragupta.webapp._jobs_events import RUNNER_KINDS, JobState, Outcome, Verb
from chitragupta.webapp._jobs_process import Group, platform_group

BUSY = "A sync or enrich is already running in this webapp."
STOPPING = "The webapp is stopping; start the job again once it is back."
UNKNOWN = "No job with that id in this webapp."

ENTRIES = {"corpus sync": ("chitragupta.corpus", "sync"), "enrich": ("chitragupta.enrich",)}
# asyncio's default of 64 KiB raises on a long result line.
LINE_LIMIT = 16 * 1024 * 1024
OUTPUT_CHARS = 2000
STDERR_BYTES = 64 * 1024
STDERR_LINES = 100
# From the interrupt to the terminate, then to the kill (plan, fact J1).
GRACES = (10.0, 5.0)
# How long a child's pipes may stay open after it exits: a process it left behind holds them.
DRAIN = 5.0
POLL = 0.1


def command_for(verb: Verb, options: list[str]) -> list[str]:
    # -P: the working directory never shadows the package the server runs.
    return [sys.executable, "-P", "-m", *ENTRIES[verb], "--json", *options]


def environment() -> dict[str, str]:
    package = str(Path(chitragupta.__file__).resolve().parent.parent)
    found = {**os.environ, "CHITRAGUPTA_PROJECT": str(config.PROJECT_ROOT)}
    found["PYTHONPATH"] = os.pathsep.join(filter(None, (package, os.environ.get("PYTHONPATH"))))
    return found


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _parsed(text: str) -> dict | None:
    # A bare carriage return would end an SSE field early; such a line goes as `output`.
    if "\r" in text:
        return None
    try:
        found = json.loads(text)
    except ValueError:
        return None
    kind = found.get("kind") if isinstance(found, dict) else None
    return found if isinstance(kind, str) and kind not in RUNNER_KINDS else None


def _tail(kept: bytearray) -> str:
    return "\n".join(bytes(kept).decode("utf-8", "replace").splitlines()[-STDERR_LINES:])


class Job:
    def __init__(self, verb: Verb, process: Process) -> None:
        self.id = secrets.token_hex(8)
        self.verb, self.process = verb, process
        self.started_at, self.ended_at = _now(), None
        self.state, self.outcome, self.exit_code = "running", None, None
        self.command: str | None = None
        self.last_id = 0
        self.stderr = bytearray()
        self.stderr_tail: str | None = None
        self.buffer = Buffer()
        self.readers: set[Reader] = set()
        self.ended = asyncio.Event()
        self.stopper: asyncio.Task | None = None

    def snapshot(self) -> JobState:
        return JobState(
            id=self.id,
            verb=self.verb,
            command=self.command,
            pid=self.process.pid,
            started_at=self.started_at,
            ended_at=self.ended_at,
            state=self.state,
            outcome=self.outcome,
            exit_code=self.exit_code,
            last_id=self.last_id,
            stderr_tail=self.stderr_tail,
        )

    def announce(self) -> None:
        data = encode({"kind": "job", "job": self.snapshot()})
        for reader in list(self.readers):
            reader.put(data)

    def take(self, raw: bytes) -> None:
        text = raw.decode("utf-8", "replace").rstrip("\r\n")
        if not text:
            return
        parsed = _parsed(text)
        if parsed is None:
            kind, text = "output", json.dumps({"kind": "output", "text": text[:OUTPUT_CHARS]})
        else:
            kind = parsed["kind"]
        if kind == "start" and isinstance(parsed.get("command"), str):
            self.command = parsed["command"]
        if kind in TERMINAL and self.outcome is None:
            self.outcome = kind
        self.last_id += 1
        line = Line(self.last_id, kind, text)
        self.buffer.add(line)
        for reader in list(self.readers):
            reader.put(line.encoded())
            if reader.cut:
                self.readers.discard(reader)

    def attach(self, after: int) -> Reader:
        reader = Reader()
        reader.load(encode({"kind": "job", "job": self.snapshot()}))
        missed, held = self.buffer.after(after)
        if missed:
            reader.load(encode({"kind": "gap", "missed": missed}))
        for line in held:
            reader.load(line.encoded())
        if self.state == "ended":
            reader.close(encode({"kind": "job", "job": self.snapshot()}))
        else:
            self.readers.add(reader)
        return reader

    def finish(self, exit_code: int) -> None:
        outcome: Outcome = self.outcome or "stopped"
        self.outcome, self.exit_code = outcome, exit_code
        self.state, self.ended_at = "ended", _now()
        if outcome in ("error", "stopped"):
            self.stderr_tail = _tail(self.stderr)
        final = encode({"kind": "job", "job": self.snapshot()})
        for reader in self.readers:
            reader.close(final)
        self.readers.clear()
        self.ended.set()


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
        self.current: Job | None = None
        self.stopping = False
        self._starting = False
        self._watchers: set[asyncio.Task] = set()

    async def start(self, verb: Verb, argv: list[str]) -> Job:
        if self.stopping:
            raise Conflict(STOPPING)
        if self._starting or (self.current is not None and self.current.state != "ended"):
            raise Conflict(BUSY)
        self._starting = True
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
            self._starting = False
        self.current = job = Job(verb, process)
        watcher = asyncio.create_task(self._watch(job))
        self._watchers.add(watcher)
        watcher.add_done_callback(self._watchers.discard)
        return job

    def job(self, job_id: str) -> Job:
        if self.current is None or self.current.id != job_id:
            raise NotFound(UNKNOWN)
        return self.current

    def attach(self, job: Job, after: int) -> Reader:
        if not self.stopping:
            return job.attach(after)
        reader = Reader()
        reader.close(encode({"kind": "closed", "why": "server_stopping"}))
        return reader

    def cancel(self, job: Job) -> bool:
        """Starts the escalation once; `False` when the job already ended."""
        if job.state == "ended":
            return False
        if job.stopper is None:
            job.state = "cancelling"
            job.announce()
            job.stopper = asyncio.create_task(self._escalate(job))
        return True

    async def _escalate(self, job: Job) -> None:
        steps = (self._group.interrupt, self._group.terminate, self._group.kill)
        for step, grace in zip(steps, (*self._graces, 0.0)):
            if job.process.returncode is not None:
                return
            step(job.process.pid)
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
        """The server's `on_stopping` callback: every job stream gets
        `closed`, and the running job is stopped as Stop stops it."""
        self.stopping = True
        job = self.current
        if job is None:
            return
        closing = encode({"kind": "closed", "why": "server_stopping"})
        for reader in job.readers:
            reader.close(closing)
        job.readers.clear()
        if self.cancel(job):
            await job.ended.wait()

    def kill_all(self) -> None:
        job = self.current
        if job is not None and job.process.returncode is None:
            self._group.kill(job.process.pid)
