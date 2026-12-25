"""One job a child process runs for the runner: its state, its numbered lines and its readers."""

import asyncio
import json
import secrets
from asyncio.subprocess import Process
from datetime import UTC, datetime

from chitragupta.webapp._jobs_buffer import TERMINAL, Buffer, Line, Reader, encode
from chitragupta.webapp._jobs_events import RUNNER_KINDS, JobState, Outcome, Verb

OUTPUT_CHARS = 2000
STDERR_LINES = 100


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
    def __init__(self, verb: Verb, process: Process, subject: str | None = None) -> None:
        self.id = secrets.token_hex(8)
        self.verb, self.process, self.subject = verb, process, subject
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
        # Once a kill began, a line the child writes as its processes die (a pool's `error`) is no
        # outcome of its own: the job was stopped.
        self.killed = False

    def snapshot(self) -> JobState:
        return JobState(
            id=self.id,
            verb=self.verb,
            subject=self.subject,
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
        if kind in TERMINAL and self.outcome is None and not self.killed:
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
