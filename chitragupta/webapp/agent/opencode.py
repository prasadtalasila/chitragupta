"""One `opencode serve` per tab, over HTTP on `127.0.0.1` with a password.

Every tool call reaches the server as a `permission.asked` event, answered
`once` or `reject` and never anything else; the home's config and the
session's ruleset, both checked, make every call ask."""

import asyncio
import contextlib
import functools
import os
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from chitragupta.core.policy.actions import Layout
from chitragupta.webapp.agent import _opencode_checks as checks
from chitragupta.webapp.agent import _opencode_items as it
from chitragupta.webapp.agent import _opencode_plugin_files as plugin_files
from chitragupta.webapp.agent import _opencode_server as server_
from chitragupta.webapp.agent import _resume, opencode_home
from chitragupta.webapp.agent._local_http import Client, Events, HttpError
from chitragupta.webapp.agent._opencode_messages import Reader
from chitragupta.webapp.agent.adapter import ApprovalRequest, Item, Withdrawn
from chitragupta.webapp.agent.events import NO_CHOICE, Choice, ModelOption

STOP_GRACE = 3.0
READY_TIMEOUT = 300.0
# OC1's request came at most a millisecond before its call's input.
HOLD_LIMIT = 5.0
NOTE = (
    "Starting OpenCode. The first start in a project installs its plugin's "
    "dependencies, which can take a few minutes."
)
NOT_RESUMED = "Could not resume `{id}`; this is a new conversation."
BY_PERSON = "Refused by the person."
TRIPPED = "A tool ran without asking: `{tool}`. The turn was stopped."
STOPPED = "The webapp stopped OpenCode while it started."
FAILURES = (checks.Refused, HttpError, OSError, ValueError, TimeoutError, KeyError, TypeError)

_END = object()


def _error(message: str, *, fatal: bool = False) -> dict:
    return {"kind": "error", "seq": 0, "agent": None, "message": message, "fatal": fatal}


class OpenCodeAdapter:
    harness = "opencode"

    def __init__(
        self, program: Sequence[str], *, cwd: Path, scope_file: Path, layout: Layout
    ) -> None:
        self._program, self._cwd, self._scope_file = tuple(program), cwd, scope_file
        self._reader = Reader(layout)
        self._queue: asyncio.Queue = asyncio.Queue()
        self._inbox: asyncio.Queue = asyncio.Queue()
        self._home: opencode_home.Home | None = None
        self._server: server_.Server | None = None
        self._client: Client | None = None
        self._events: Events | None = None
        self._starting: asyncio.Task | None = None
        self._pumping: asyncio.Task | None = None
        self._rules: list[dict] = []
        self._refused: str | None = None
        self._stopping = False
        self._choice: Choice = NO_CHOICE
        self.note: str | None = None
        self.hold, self.ready_timeout = HOLD_LIMIT, READY_TIMEOUT

    @property
    def session_id(self) -> str | None:
        return self._reader.session_id

    @property
    def resume(self) -> str | None:
        if self._home is None:
            return None
        return _resume.opencode(opencode_home.data_home(self._home), self._reader.session_id)

    environment = property(lambda self: opencode_home.serving(self._home))

    async def start(self, resume: str | None = None) -> None:
        """Starts the server in the background: `note` is set until it is
        ready, and a `session` item follows."""
        self._stopping = False
        self.note = NOTE
        if self._pumping is None:
            self._pumping = asyncio.create_task(self._pump())
        self._starting = asyncio.create_task(self._start(resume))

    async def _start(self, resume: str | None) -> None:
        stages = (self._launch, self._ready, functools.partial(self._open, resume))
        try:
            for stage in stages:
                await stage()
                # A stop during a stage found no server to end, or one not yet ready.
                if self._stopping:
                    raise checks.Refused(STOPPED)
        # The server's answers are not a stable contract: any failure must end
        # the process, or a failed start leaves it running.
        except Exception as exc:  # noqa: BLE001
            await self._failed(exc)
        finally:
            self.note = None
            self._queue.put_nowait({"kind": "session", "seq": 0, "agent": None})

    async def _failed(self, exc: BaseException) -> None:
        server = self._server
        if server is not None:
            await self._end(server)
        if self._stopping:
            return
        said = await server.said() if server is not None else ""
        message = (
            str(exc) if isinstance(exc, checks.Refused) else f"OpenCode could not start ({exc})."
        )
        self._refused = message + (f" It said: {said}" if said else "")
        self._queue.put_nowait(_error(self._refused, fatal=True))

    async def _launch(self) -> None:
        self._home = opencode_home.prepare()
        plugin_files.write(self._scope_file, self._reader.layout, os.environ)
        # Tracked once spawned, so `kill` ends a server still launching.
        track = functools.partial(setattr, self, "_server")
        self._server = await server_.launch(
            self._program, self._cwd, self._home, self._scope_file, track
        )
        port = await server_.port(self._server)
        self._client = Client(port, self._server.password)
        self._server.tasks.append(asyncio.create_task(self._watch(self._server)))
        server = self._server
        self._events = Events(self._client, self._inbox.put_nowait, lambda: self._ended(server))
        # `GET /event` answers only once the project has loaded, as `GET /config` does.
        try:
            await asyncio.to_thread(self._events.open, self.ready_timeout)
        except TimeoutError:
            raise checks.Refused(server_.SLOW.format(seconds=self.ready_timeout)) from None

    async def _ready(self) -> None:
        self._rules = await server_.ready(self._client, self._scope_file, self.ready_timeout)

    async def _open(self, resume: str | None) -> None:
        resume = resume or self._reader.session_id
        found, opened = await server_.open_session(self._client, self._rules, resume)
        if resume and not found:
            self._queue.put_nowait(_error(NOT_RESUMED.format(id=resume)))
        self._reader.session_id = opened

    async def models(self) -> list[ModelOption]:
        if self._starting is not None:
            await asyncio.shield(self._starting)
        if self._refused is not None:
            return []
        return it.options(await self._call("GET", "/config/providers"))

    async def choose(self, choice: Choice) -> None:
        self._choice = choice

    async def _call(self, method: str, path: str, body: object = None) -> object:
        if self._client is None:
            raise checks.Refused("OpenCode is not running.")
        return await self._client.call(method, path, body)

    async def send(self, text: str) -> None:
        if self._starting is not None:
            await asyncio.shield(self._starting)
        if self._refused is None and not self._alive():
            await self.start(self._reader.session_id)
            await asyncio.shield(self._starting)
        if self._refused is not None:
            self._queue.put_nowait(_error(self._refused, fatal=True))
            return
        self._reader.running = True
        path = f"/session/{quote(self._reader.session_id or '', safe='')}/prompt_async"
        try:
            body = {"parts": [{"type": "text", "text": text}], **it.chosen(self._choice)}
            await self._call("POST", path, body)
        except FAILURES as exc:
            self._reader.running = False
            self._queue.put_nowait(_error(f"OpenCode did not take the prompt ({exc})."))
            self._queue.put_nowait(self._reader.turn_end("error"))

    async def messages(self) -> AsyncIterator[Item]:
        while (item := await self._queue.get()) is not _END:
            yield item

    async def answer(self, request: ApprovalRequest, allow: bool, message: str = "") -> None:
        if self._reader.take(request.request, allow, message) is not None:
            await self._reply(request.request, "once" if allow else "reject", message)

    async def _reply(self, request: str, reply: Literal["once", "reject"], message: str) -> None:
        body = (
            {"reply": reply}
            if reply == "once"
            else {"reply": reply, "message": message or BY_PERSON}
        )
        with contextlib.suppress(*FAILURES):
            await self._call("POST", f"/permission/{quote(request, safe='')}/reply", body)

    async def interrupt(self) -> None:
        # Withdrawn before any reply: a reply can end the turn before it returns.
        found = self._reader.interrupted()
        abort = self._reader.aborting
        for item in sorted(found, key=lambda item: isinstance(item, it.Reply)):
            await self._item(item)
        if abort and self._reader.session_id:
            with contextlib.suppress(*FAILURES):
                await self._call(
                    "POST", f"/session/{quote(self._reader.session_id, safe='')}/abort"
                )

    async def stop(self) -> None:
        self._stopping = True
        if self._server is not None:
            await self._end(self._server)
        if self._starting is not None:
            with contextlib.suppress(Exception):
                await self._starting
        if self._pumping is not None:
            self._inbox.put_nowait(_END)
            await self._pumping
            self._pumping = None
        for item in self._lost("interrupted"):
            self._queue.put_nowait(item)
        plugin_files.remove(self._scope_file)
        self._queue.put_nowait(_END)

    def kill(self) -> None:
        if self._server is not None:
            self._server.kill()

    def _alive(self) -> bool:
        return self._server is not None and self._server.alive and self._client is not None

    def _lost(self, stop: str) -> list:
        lost = self._reader.lost(stop)
        return [i for i in lost if isinstance(i, Withdrawn)] + [
            i for i in lost if isinstance(i, dict)
        ]

    # The server first: its end ends the stream's read on every platform,
    # where a shutdown socket does not on Windows.
    async def _end(self, server: server_.Server) -> None:
        await server.end(STOP_GRACE)
        await asyncio.to_thread(self._close_events)

    def _close_events(self) -> None:
        events, self._events = self._events, None
        if events is not None:
            events.close()

    # The stream ending while the server lives leaves nothing to read its
    # requests: end the server, and `_watch` reports it.
    def _ended(self, server: server_.Server) -> None:
        if not self._stopping and server is self._server:
            server.kill()

    async def _watch(self, server: server_.Server) -> None:
        code = await server.process.wait()
        said = await server.said()
        if self._stopping or self.note is not None or server is not self._server:
            return
        self._client = None
        await asyncio.to_thread(self._close_events)
        found = self._lost("error")
        crash = _error(
            f"OpenCode exited unexpectedly (exit code {code})."
            + (f" It said: {said}" if said else "")
            + " The next prompt resumes the conversation."
        )
        for item in [*(i for i in found if isinstance(i, Withdrawn)), crash]:
            self._queue.put_nowait(item)
        for item in (i for i in found if isinstance(i, dict)):
            self._queue.put_nowait(item)

    async def _pump(self) -> None:
        while (event := await self._inbox.get()) is not _END:
            try:
                items = (
                    self._reader.expire(event.request)
                    if isinstance(event, it.Held)
                    else self._read(event)
                )
                for item in items:
                    await self._item(item)
            # The event stream is not a stable API: a shape the reader does
            # not expect must not end the pump, which would hang the stream.
            except Exception as exc:  # noqa: BLE001
                self._queue.put_nowait(
                    _error(f"OpenCode sent an event the webapp could not read ({exc}).")
                )

    def _read(self, event: object) -> list:
        if event is None:
            return [_error("OpenCode sent an event that is not JSON; it was skipped.")]
        return self._reader.read(event)

    async def _item(self, item: object) -> None:
        if isinstance(item, it.Reply):
            await self._reply(item.request, item.reply, item.message)
        elif isinstance(item, it.Held):
            loop = asyncio.get_running_loop()
            loop.call_later(self.hold, self._inbox.put_nowait, item)
        elif isinstance(item, it.RejectQuestion):
            with contextlib.suppress(*FAILURES):
                await self._call("POST", f"/question/{quote(item.request, safe='')}/reject")
        elif isinstance(item, it.Tripped):
            self._queue.put_nowait(_error(TRIPPED.format(tool=item.tool)))
            await self.interrupt()
        else:
            self._queue.put_nowait(item)
