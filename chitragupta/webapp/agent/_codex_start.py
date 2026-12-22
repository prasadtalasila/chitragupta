"""A `codex app-server`'s start, before any prompt: the handshake, every
check `_codex_checks` makes, the probe, and the session's own thread. Each
check raises `Refused`, so no thread of the session starts unchecked."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.policy.scope import VARIABLE
from chitragupta.core.version import installed_version
from chitragupta.webapp.agent import _codex_checks as checks
from chitragupta.webapp.agent import _codex_probe as probe
from chitragupta.webapp.agent._codex_values import option
from chitragupta.webapp.agent.events import ModelOption

Call = Callable[[str, dict], Awaitable[dict]]


@dataclass(frozen=True)
class Start:
    call: Call
    write: Callable[[dict], Awaitable[bool]]
    notice: Callable[[str], None]
    keep: Callable[[probe.Probe], None]
    cwd: Path
    home: Path
    scope_file: Path


async def handshake(start: Start, resume: str | None) -> dict:
    """The session thread's `thread/start` or `thread/resume` answer."""
    client = {"name": "chitragupta-webapp", "version": installed_version()}
    await start.call("initialize", {"clientInfo": client})
    await start.write({"jsonrpc": "2.0", "method": "initialized"})
    read = await start.call("config/read", {"cwd": str(start.cwd)})
    checks.check(checks.found(read, start.home))
    checks.check_rules(start.cwd)
    if warned := checks.warn_unreported(read.get("config") or {}):
        start.notice(warned)
    if checks.gate_untrusted(await start.call("hooks/list", {"cwds": [str(start.cwd)]})):
        start.notice(checks.GATE_UNTRUSTED)
    await probe.run(start.call, start.cwd, start.keep)
    scope = {f"shell_environment_policy.set.{VARIABLE}": str(start.scope_file)}
    params = {"cwd": str(start.cwd), **checks.THREAD, "config": scope}
    if resume:
        resumed = {"threadId": resume, "excludeTurns": True, **params}
        started = await start.call("thread/resume", resumed)
    else:
        started = await start.call("thread/start", {**params, "ephemeral": False})
    # A thread can change what Codex loads (CX11): check it as it now is.
    read = await start.call("config/read", {"cwd": str(start.cwd)})
    checks.check(checks.found(read, start.home, started))
    return started


async def models(call: Call) -> list[ModelOption]:
    found: list[ModelOption] = []
    cursor = None
    while True:
        page = await call("model/list", {"cursor": cursor} if cursor else {})
        found += [option(model) for model in page.get("data") or []]
        cursor = page.get("nextCursor")
        if not cursor:
            return [each for each in found if each["id"]]
