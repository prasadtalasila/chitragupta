"""One Claude Code process in stream-json mode, and its control protocol. Every tool call reaches
the server as a `can_use_tool` request: the settings file's hook answers *ask* for every call, and
nothing here may ever pass `--dangerously-skip-permissions` or `--allowedTools`.
"""

import asyncio
import contextlib
import itertools
import json
import os
import sys
from asyncio.subprocess import PIPE, Process
from collections.abc import AsyncIterator, Mapping, Sequence
from pathlib import Path

from chitragupta.core.policy.scope import VARIABLE
from chitragupta.core.terminal_profile import quoted
from chitragupta.webapp.agent import _claude_messages as cm
from chitragupta.webapp.agent import _pipes, _resume
from chitragupta.webapp.agent._errors import error, exited
from chitragupta.webapp.agent.adapter import ApprovalRequest, Item, Withdrawn
from chitragupta.webapp.agent.events import NO_CHOICE, Choice, ModelOption

FLAGS = (
    "-p",
    "--input-format",
    "stream-json",
    "--output-format",
    "stream-json",
    "--verbose",
    "--include-partial-messages",
    "--permission-prompt-tool",
    "stdio",
    "--permission-mode",
    "default",
    "--replay-user-messages",
)
SETTINGS_NAME = "claude-settings.json"
HOOK = Path(__file__).with_name("_ask_hook.py")
HOOK_TIMEOUT = 10
STOP_GRACE = 3.0
LINE_LIMIT = 1 << 26
# `can_use_tool` names no working directory and `decide` judges from the root, so a `cd` must
# not outlast its own Bash call.
ROOT_KEPT = {"CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR": "1"}

_END = object()


def hook_command(python: str = sys.executable) -> str:
    # -I -S: a module planted in the project cannot shadow the hook's imports.
    return " ".join((quoted(python), "-I", "-S", quoted(str(HOOK))))


def write_settings(directory: Path) -> Path:
    hook = {"type": "command", "command": hook_command(), "timeout": HOOK_TIMEOUT}
    settings = {"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [hook]}]}}
    path = directory / SETTINGS_NAME
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
    return path


class ClaudeAdapter:
    harness = "claude"
    note = None

    def __init__(
        self, program: Sequence[str], *, cwd: Path, settings: Path, scope_file: Path
    ) -> None:
        self._program = tuple(program)
        self._cwd, self._settings, self._scope_file = cwd, settings, scope_file
        self._reader = cm.Reader(cwd.resolve())
        self._queue: asyncio.Queue = asyncio.Queue()
        self._ids = itertools.count(1)
        self._process: Process | None = None
        self._pumping: asyncio.Task | None = None
        self._stopping = False
        self._ended = False
        self._choice: Choice = NO_CHOICE
        self._listed = asyncio.Event()
        self._options: list[ModelOption] = []

    @property
    def session_id(self) -> str | None:
        return self._reader.session_id

    @property
    def resume(self) -> str | None:
        return _resume.claude(self._reader.session_id)

    @property
    def environment(self) -> Mapping[str, str]:
        return os.environ

    def command(self, resume: str | None = None) -> list[str]:
        found = [*self._program, *FLAGS, "--settings", str(self._settings)]
        found += ["--resume", resume] if resume else []
        # Both on every start: `--resume` alone brings back the model, not the effort.
        for flag, value in (
            ("--model", self._choice["model"]),
            ("--effort", self._choice["effort"]),
        ):
            found += [flag, value] if value else []
        return found

    async def models(self) -> list[ModelOption]:
        await self._listed.wait()
        return self._options

    async def choose(self, choice: Choice) -> None:
        """Restarts the process, which takes both only as flags."""
        self._choice = choice
        if self._process is not None:
            self._stopping = True
            await self._end(self._process)
            await self._finished()
            await self.start(self._reader.session_id)

    async def start(self, resume: str | None = None) -> None:
        if self._ended:
            return
        self._stopping = False
        if not self._options:
            self._listed.clear()
        self._reader.session_id = resume or self._reader.session_id
        try:
            process = await asyncio.create_subprocess_exec(
                *self.command(resume),
                cwd=self._cwd,
                env={**os.environ, VARIABLE: str(self._scope_file), **ROOT_KEPT},
                stdin=PIPE,
                stdout=PIPE,
                stderr=PIPE,
                limit=LINE_LIMIT,
            )
        except OSError as exc:
            self._queue.put_nowait(error(f"Claude Code could not start: {exc}", fatal=True))
            self._listed.set()
            return
        self._process = process
        # `stop` ran while the process started, and found only the old one.
        if self._ended:
            self._listed.set()
            await self._end(process)
            return
        self._pumping = asyncio.create_task(
            self._pump(process, asyncio.create_task(_pipes.tail(process.stderr)))
        )
        await self._write(cm.control(f"initialize_{next(self._ids)}", "initialize", hooks=None))

    async def send(self, text: str) -> None:
        message = cm.prompt(text)
        self._reader.asked(text)
        if not self._alive() or not await self._write(message):
            self._reader.running = False
            await self._finished()
            await self.start(self._reader.session_id)
            self._reader.asked(text)
            await self._write(message)

    async def messages(self) -> AsyncIterator[Item]:
        while (item := await self._queue.get()) is not _END:
            yield item

    async def answer(self, request: ApprovalRequest, allow: bool, message: str = "") -> None:
        if self._reader.pending.pop(request.request, None) is not None:
            await self._write(cm.answer(request, allow, message))

    async def interrupt(self) -> None:
        for item in self._reader.stopped():
            self._queue.put_nowait(item)
        await self._write(cm.control(f"interrupt_{next(self._ids)}", "interrupt"))

    async def stop(self) -> None:
        self._stopping = self._ended = True
        if self._process is not None:
            await self._end(self._process)
            await self._finished()
        self._queue.put_nowait(_END)

    def kill(self) -> None:
        if self._process is not None:
            with contextlib.suppress(ProcessLookupError):
                self._process.kill()

    def _alive(self) -> bool:
        return self._process is not None and self._process.returncode is None

    async def _finished(self) -> None:
        if self._pumping is not None:
            await self._pumping

    async def _write(self, message: dict) -> bool:
        return await _pipes.write(self._process, message)

    async def _end(self, process: Process) -> None:
        await _pipes.end(process, STOP_GRACE)

    async def _pump(self, process: Process, stderr: asyncio.Task) -> None:
        while True:
            try:
                line = await process.stdout.readline()
            except ValueError:
                self._queue.put_nowait(
                    error("Claude Code wrote a line too long to read; it was skipped.")
                )
                continue
            if not line:
                break
            await self._line(line)
        said, code = await stderr, await process.wait()
        self._listed.set()
        lost = self._reader.lost("interrupted" if self._stopping else "error")
        crash = [] if self._stopping else [exited("Claude Code", code, said)]
        for item in [
            *(i for i in lost if isinstance(i, Withdrawn)),
            *crash,
            *(i for i in lost if isinstance(i, dict)),
        ]:
            self._queue.put_nowait(item)

    async def _line(self, line: bytes) -> None:
        try:
            message = json.loads(line)
        except ValueError:
            self._queue.put_nowait(
                error("Claude Code wrote a line that is not JSON; it was skipped.")
            )
            return
        if not isinstance(message, dict):
            return
        try:
            items = self._reader.read(message)
        # The protocol is not a stable API: a shape the reader does not
        # expect must not end the pump, which would hang the stream.
        except Exception as exc:  # noqa: BLE001
            self._queue.put_nowait(error(f"Claude Code sent a message it could not read ({exc})."))
            return
        for item in items:
            if isinstance(item, cm.Reply):
                await self._write(item.message)
            elif isinstance(item, cm.Listed):
                self._options = item.options
                self._listed.set()
            else:
                self._queue.put_nowait(item)
