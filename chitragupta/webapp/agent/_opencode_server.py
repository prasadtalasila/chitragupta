"""One `opencode serve` process, started on `127.0.0.1` with a new password in the webapp's home."""

import asyncio
import contextlib
import os
import re
import secrets
import subprocess
import sys
from asyncio.subprocess import PIPE, Process
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from chitragupta.core.policy.opencode import PASSWORD
from chitragupta.core.policy.scope import VARIABLE
from chitragupta.webapp.agent import _opencode_checks as checks
from chitragupta.webapp.agent import _opencode_plugin_files as plugin_files
from chitragupta.webapp.agent import _pipes, opencode_home
from chitragupta.webapp.agent._local_http import Client, HttpError
from chitragupta.webapp.agent._opencode_checks import Refused
from chitragupta.webapp.agent.adapter import mapping

PORT_TIMEOUT = 30.0
READY_FILE_WAIT = 10.0
# A child the server started can hold its pipes open after it ends, and
# asyncio's `wait` returns only once they close.
PIPE_WAIT = 5.0
NOTE = (
    "Starting OpenCode. The first start in a project installs its plugin's "
    "dependencies, which can take a few minutes."
)
NOT_RESUMED = "Could not resume `{id}`; this is a new conversation."
BY_PERSON = "Refused by the person."
STOPPED = "The webapp stopped OpenCode while it started."
SLOW = (
    "OpenCode did not load this project within {seconds:g} s. Run `opencode` once in "
    "this project in a terminal, with network access, then try again."
)
NOT_READY = "The webapp's OpenCode plugin did not load, so the webapp will not send a prompt."
NOT_KEPT = "OpenCode did not keep the webapp's rules for this session."
UNREAD_SAVED = (
    "OpenCode's saved permissions could not be read, so the webapp will not send a prompt."
)
LISTENING = re.compile(rb"listening on http://127\.0\.0\.1:(\d+)")


@dataclass
class Server:
    process: Process
    password: str
    stderr: asyncio.Task
    port: int = 0
    tasks: list[asyncio.Task] = field(default_factory=list)

    @property
    def alive(self) -> bool:
        return self.process.returncode is None

    async def said(self) -> str:
        try:
            kept = await asyncio.wait_for(asyncio.shield(self.stderr), PIPE_WAIT)
        except TimeoutError:
            return ""
        return kept.decode("utf-8", "replace").strip()

    def kill(self) -> None:
        with contextlib.suppress(ProcessLookupError):
            self.process.kill()

    async def end(self, grace: float) -> None:
        """No stdin to close, so it terminates at once."""
        with contextlib.suppress(ProcessLookupError):
            self.process.terminate()
        try:
            await asyncio.wait_for(self.process.wait(), grace)
        except TimeoutError:
            self.kill()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.process.wait(), PIPE_WAIT)
        for task in self.tasks:
            task.cancel()


def command(program: Sequence[str]) -> list[str]:
    # Never `--mdns`, which binds every address, nor `--cors`.
    return [*program, "serve", "--port", "0", "--hostname", "127.0.0.1"]


async def launch(
    program: Sequence[str],
    cwd: Path,
    home: opencode_home.Home,
    scope_file: Path,
    spawned: Callable[[Server], object],
) -> Server:
    password = secrets.token_urlsafe(32)
    env = opencode_home.environment(home, os.environ)
    env |= {PASSWORD: password, VARIABLE: str(scope_file)}
    try:
        process = await asyncio.create_subprocess_exec(
            *command(program),
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=PIPE,
            stderr=PIPE,
        )
    except OSError as exc:
        raise Refused(f"OpenCode could not start: {exc}") from None
    server = Server(process, password, asyncio.create_task(_pipes.tail(process.stderr)))
    spawned(server)
    return server


async def _drain(stream: asyncio.StreamReader) -> None:
    while await stream.read(1 << 16):
        pass


async def _listening(server: Server) -> int:
    while line := await server.process.stdout.readline():
        found = LISTENING.search(line)
        if found:
            return int(found.group(1))
    raise Refused("OpenCode exited before it said which port it listens on")


async def port(server: Server, timeout: float | None = None) -> int:
    """Stdout is then drained, so a later line never blocks the server."""
    timeout = timeout or PORT_TIMEOUT
    try:
        server.port = await asyncio.wait_for(_listening(server), timeout)
    except TimeoutError:
        raise Refused(
            f"OpenCode did not say which port it listens on within {timeout:g} s"
        ) from None
    server.tasks.append(asyncio.create_task(_drain(server.process.stdout)))
    return server.port


async def ready(client: Client, scope_file: Path, timeout: float) -> list[dict]:
    """Checks the server runs under the home's settings with the plugin loaded, and deletes any
    saved grant.
    """
    try:
        config = mapping(await client.call("GET", "/config", None, timeout))
    except TimeoutError:
        raise Refused(SLOW.format(seconds=timeout)) from None
    checks.check(checks.mismatches(config))
    for _ in range(int(READY_FILE_WAIT / 0.05)):
        if plugin_files.ready(scope_file):
            break
        await asyncio.sleep(0.05)
    else:
        raise Refused(NOT_READY)
    saved = await client.call("GET", "/api/permission/saved")
    # A grant left in place would let a call run with no request.
    if not isinstance(saved, Mapping | None):
        raise Refused(UNREAD_SAVED)
    for grant in (saved or {}).get("data") or []:
        await client.call("DELETE", f"/api/permission/saved/{quote(str(grant['id']), safe='')}")
        sys.stderr.write("chitragupta webapp: deleted a permission OpenCode had saved.\n")
    tools = await client.call("GET", "/experimental/tool/ids")
    return checks.ruleset(config, tools, await client.call("GET", "/mcp"))


async def open_session(client: Client, rules: list[dict], resume: str | None) -> tuple[bool, str]:
    """Whether `resume` was found, and the session's id: the found one with today's rules appended,
    else a new one.
    """
    found = None
    if resume:
        with contextlib.suppress(HttpError):
            found = await client.call("GET", f"/session/{quote(resume, safe='')}")
    if found:
        path = f"/session/{quote(resume, safe='')}"
        echo = await client.call("PATCH", path, {"permission": rules})
    else:
        body = {"title": "chitragupta webapp", "permission": rules}
        echo = await client.call("POST", "/session", body)
    if not checks.echoed(rules, echo, patched=bool(found)):
        raise Refused(NOT_KEPT)
    return bool(found), resume if found else echo["id"]


def reply_route(request: str, reply: str, message: str) -> tuple[str, dict]:
    body = (
        {"reply": reply} if reply == "once" else {"reply": reply, "message": message or BY_PERSON}
    )
    return f"/permission/{quote(request, safe='')}/reply", body


def session_route(session: str, action: str) -> str:
    return f"/session/{quote(session, safe='')}/{action}"


def reject_route(request: str) -> str:
    return f"/question/{quote(request, safe='')}/reject"


def failure(exc: BaseException, said: str) -> str:
    message = str(exc) if isinstance(exc, Refused) else f"OpenCode could not start ({exc})."
    return message + (f" It said: {said}" if said else "")
