"""One `codex app-server` process over stdio, and its JSON-RPC.

Every command and patch reaches the server as an approval request: the
thread runs with `approvalPolicy: "untrusted"`, and the home's config,
checked through `config/read`, turns off what would run without one."""

import asyncio
import contextlib
import itertools
import json
import os
from asyncio.subprocess import PIPE, Process
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

from chitragupta.core.version import installed_version
from chitragupta.core.policy.scope import VARIABLE
from chitragupta.webapp.agent import _codex_checks as checks
from chitragupta.webapp.agent import _codex_messages as cx
from chitragupta.webapp.agent import _codex_probe as probe
from chitragupta.webapp.agent import _pipes, _resume
from chitragupta.webapp.agent.adapter import ApprovalRequest, Item, Withdrawn

STOP_GRACE = 3.0
CALL_TIMEOUT = 60.0
LINE_LIMIT = 1 << 26
TRIPPED = "A tool ran without asking: `{kind}`. The turn was stopped."

_END = object()


def _error(message: str, *, fatal: bool = False) -> dict:
    return {"kind": "error", "seq": 0, "agent": None, "message": message, "fatal": fatal}


def _exited(code: int | None, stderr: bytes) -> dict:
    said = stderr.decode("utf-8", "replace").strip()
    return _error(
        f"Codex exited unexpectedly (exit code {code})."
        + (f" It said: {said}" if said else "")
        + " The next prompt resumes the conversation."
    )


class CodexAdapter:
    harness = "codex"

    def __init__(self, program: Sequence[str], *, cwd: Path, home: Path, scope_file: Path) -> None:
        self._program = tuple(program)
        self._cwd, self._home, self._scope_file = cwd, home, scope_file
        self._reader = cx.Reader(cwd.resolve())
        self._queue: asyncio.Queue = asyncio.Queue()
        self._ids = itertools.count(1)
        self._calls: dict[int, asyncio.Future] = {}
        self._process: Process | None = None
        self._pumping: asyncio.Task | None = None
        self._stopping = self._starting = False
        self._refused: str | None = None
        self._probe: probe.Probe | None = None

    @property
    def session_id(self) -> str | None:
        return self._reader.thread_id

    @property
    def resume(self) -> str | None:
        return _resume.codex(self._home, self._reader.thread_id)

    def command(self) -> list[str]:
        return [*self._program, "app-server"]

    async def start(self, resume: str | None = None) -> None:
        self._stopping = False
        self._reader.thread_id = resume or self._reader.thread_id
        self._reader.generation += 1
        try:
            process = await asyncio.create_subprocess_exec(
                *self.command(),
                cwd=self._cwd,
                env={**os.environ, "CODEX_HOME": str(self._home), VARIABLE: str(self._scope_file)},
                stdin=PIPE,
                stdout=PIPE,
                stderr=PIPE,
                limit=LINE_LIMIT,
            )
        except OSError as exc:
            self._queue.put_nowait(_error(f"Codex could not start: {exc}", fatal=True))
            return
        self._process = process
        self._pumping = asyncio.create_task(
            self._pump(process, asyncio.create_task(_pipes.tail(process.stderr)))
        )
        self._starting = True
        try:
            await self._handshake(resume)
        except checks.Refused as exc:
            self._refused = str(exc)
            self._queue.put_nowait(_error(self._refused, fatal=True))
            self._stopping = True
            await self._end(process)
        finally:
            self._starting = False

    async def _handshake(self, resume: str | None) -> None:
        client = {"name": "chitragupta-webapp", "version": installed_version()}
        await self._call("initialize", {"clientInfo": client})
        await self._write({"jsonrpc": "2.0", "method": "initialized"})
        config = await self._call("config/read", {"cwd": str(self._cwd)})
        checks.check(checks.mismatches(config.get("config") or {}) + self._foreign(config))
        checks.check_rules(self._cwd)
        if warned := checks.warn_unreported(config.get("config") or {}):
            self._queue.put_nowait(_error(warned))
        if checks.gate_untrusted(await self._call("hooks/list", {"cwds": [str(self._cwd)]})):
            self._queue.put_nowait(_error(checks.GATE_UNTRUSTED))
        await self._probed()
        scope = {f"shell_environment_policy.set.{VARIABLE}": str(self._scope_file)}
        params = {"cwd": str(self._cwd), **checks.THREAD, "config": scope}
        if resume:
            started = await self._call(
                "thread/resume", {"threadId": resume, "excludeTurns": True, **params}
            )
        else:
            started = await self._call("thread/start", {**params, "ephemeral": False})
        # A thread can change what Codex loads (CX11): check it as it now is.
        config = await self._call("config/read", {"cwd": str(self._cwd)})
        found = checks.mismatches(config.get("config") or {}, started) + self._foreign(config)
        checks.check(found)
        self._reader.thread_id = cx.as_text((started.get("thread") or {}).get("id")) or resume

    def _foreign(self, config: dict) -> list[str]:
        return checks.foreign(config, self._home)

    async def _probed(self) -> None:
        async with probe.standin() as port:
            started = await self._call("thread/start", probe.params(self._cwd, port))
            self._probe = probe.Probe(cx.as_text((started.get("thread") or {}).get("id")))
            if self._probe.thread:
                await self._call("turn/start", probe.turn(self._probe.thread))
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._probe.ended.wait(), probe.TIMEOUT)
        if said := self._probe.verdict():
            raise checks.Refused(said)

    async def send(self, text: str) -> None:
        if self._refused is not None:
            self._queue.put_nowait(_error(self._refused, fatal=True))
            return
        if not self._alive():
            await self._finished()
            await self.start(self._reader.thread_id)
            if not self._alive():
                return
        self._reader.running = True
        params = {
            "threadId": self._reader.thread_id,
            "input": [{"type": "text", "text": text, "text_elements": []}],
        }
        try:
            started = await self._call("turn/start", params)
        except checks.Refused as exc:
            self._reader.running = False
            self._queue.put_nowait(_error(str(exc)))
            self._queue.put_nowait(
                {
                    "kind": "turn_end",
                    "seq": 0,
                    "agent": None,
                    "stop": "error",
                    "session_id": self._reader.thread_id,
                    "resume": None,
                }
            )
            return
        self._reader.turn_id = cx.as_text((started.get("turn") or {}).get("id")) or None

    async def messages(self) -> AsyncIterator[Item]:
        while (item := await self._queue.get()) is not _END:
            yield item

    async def answer(self, request: ApprovalRequest, allow: bool, message: str = "") -> None:
        rpc = self._reader.take(request.request, allow, message)
        if rpc is not None:
            await self._write(cx.answer(rpc, allow))

    async def interrupt(self) -> None:
        for key in list(self._reader.pending):
            await self._write(cx.answer(self._reader.take(key, False), False))
            self._queue.put_nowait(Withdrawn(key, "interrupt"))
        if self._reader.running and self._reader.turn_id:
            await self._stop_turn(self._reader.thread_id, self._reader.turn_id)

    async def _stop_turn(self, thread: str | None, turn: str | None) -> None:
        params = {"threadId": thread, "turnId": turn}
        await self._write(
            {"jsonrpc": "2.0", "id": next(self._ids), "method": "turn/interrupt", "params": params}
        )

    async def stop(self) -> None:
        self._stopping = True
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

    async def _call(self, method: str, params: dict) -> dict:
        rpc = next(self._ids)
        waiting = asyncio.get_running_loop().create_future()
        self._calls[rpc] = waiting
        sent = await self._write({"jsonrpc": "2.0", "id": rpc, "method": method, "params": params})
        try:
            if not sent:
                raise checks.Refused(f"Codex did not take the {method} request: it has exited.")
            try:
                response = await asyncio.wait_for(waiting, CALL_TIMEOUT)
            except TimeoutError:
                raise checks.Refused(f"Codex did not answer {method} in time.") from None
        finally:
            self._calls.pop(rpc, None)
        if "error" in response:
            said = cx.as_text((response.get("error") or {}).get("message")) or "no reason given"
            raise checks.Refused(f"Codex refused {method}: {said}")
        result = response.get("result")
        return result if isinstance(result, dict) else {}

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
                    _error("Codex wrote a line too long to read; it was skipped.")
                )
                continue
            if not line:
                break
            await self._line(line)
        said, code = await stderr, await process.wait()
        if self._probe is not None:
            self._probe.ended.set()
        for waiting in self._calls.values():
            with contextlib.suppress(asyncio.InvalidStateError):
                waiting.set_exception(checks.Refused(f"Codex exited (exit code {code})."))
        quiet = self._stopping or self._starting
        lost = self._reader.lost("interrupted" if quiet else "error")
        crash = [] if quiet else [_exited(code, said)]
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
            self._queue.put_nowait(_error("Codex wrote a line that is not JSON; it was skipped."))
            return
        if not isinstance(message, dict):
            return
        try:
            items = self._read(message)
        # The protocol is not a stable API: a shape the reader does not
        # expect must not end the pump, which would hang the stream.
        except Exception as exc:  # noqa: BLE001
            self._queue.put_nowait(_error(f"Codex sent a message it could not read ({exc})."))
            return
        for item in items:
            await self._item(item)

    def _read(self, message: dict) -> list:
        if "method" not in message:
            waiting = self._calls.get(message.get("id"))
            if waiting is not None and not waiting.done():
                waiting.set_result(message)
            return []
        if self._probe is not None and self._probe.owns(message):
            return [cx.Reply(reply) for reply in self._probe.read(message)]
        if "id" in message:
            return self._reader.request(message)
        return self._reader.notification(message)

    async def _item(self, item: object) -> None:
        if isinstance(item, cx.Reply):
            await self._write(item.message)
        elif isinstance(item, cx.Tripped):
            self._queue.put_nowait(_error(TRIPPED.format(kind=item.kind)))
            await self.interrupt()
            if item.thread != self._reader.thread_id and item.thread and item.turn:
                await self._stop_turn(item.thread, item.turn)
        else:
            self._queue.put_nowait(item)
