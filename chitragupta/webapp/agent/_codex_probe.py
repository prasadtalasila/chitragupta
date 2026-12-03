"""Whether Codex asks before a command it counts as safe, checked at every
start before any prompt (CX10): an ephemeral thread whose model is a
stand-in on 127.0.0.1 that calls `ls` once, then answers. No setting turns
off Codex's own list of safe commands, so this is how it is pinned."""

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.webapp.agent import _codex_checks as checks

PROVIDER = "chitragupta-probe"
LINE = "ls"
TIMEOUT = 30.0
PROMPT = "Run ls."
RAN = (
    "Codex ran `ls`, a command it counts as safe, without asking the webapp "
    "first, so it may run other such commands without a card. The webapp will "
    "not send it a prompt. A newer Codex may have changed what "
    '`approvalPolicy: "untrusted"` asks for.'
)
UNASKED = (
    "Codex did not show that it asks before a command: its check at start, a "
    "stand-in model calling `ls`, {why}. The webapp will not send it a prompt."
)
COMMAND = "commandExecution"


def params(root: Path, port: int) -> dict:
    provider = {"name": PROVIDER, "base_url": f"http://127.0.0.1:{port}/v1"}
    return {
        "cwd": str(root),
        **checks.THREAD,
        "ephemeral": True,
        "model": PROVIDER,
        "modelProvider": PROVIDER,
        "config": {f"model_providers.{PROVIDER}": provider | {"wire_api": "responses"}},
    }


def turn(thread: str) -> dict:
    return {"threadId": thread, "input": [{"type": "text", "text": PROMPT, "text_elements": []}]}


@dataclass
class Probe:
    thread: str
    asked: bool = False
    ran: bool = False
    ended: asyncio.Event = field(default_factory=asyncio.Event)

    def owns(self, message: Mapping) -> bool:
        return (message.get("params") or {}).get("threadId") == self.thread

    def read(self, message: Mapping) -> list[dict]:
        """The replies to send: every request on the probe's thread is
        declined, so `ls` never runs once Codex asks."""
        method, item = message.get("method"), (message.get("params") or {}).get("item") or {}
        if "id" in message:
            self.asked |= method == f"item/{COMMAND}/requestApproval"
            return [{"jsonrpc": "2.0", "id": message["id"], "result": {"decision": "decline"}}]
        self.ran |= method == f"item/{COMMAND}/outputDelta"
        self.ran |= (
            method == "item/completed"
            and item.get("type") == COMMAND
            and item.get("status") != "declined"
        )
        if method == "turn/completed":
            self.ended.set()
        return []

    def verdict(self) -> str | None:
        if self.ran:
            return RAN
        if not self.ended.is_set():
            return UNASKED.format(why="did not finish in time")
        if not self.asked:
            return UNASKED.format(why="ended without a request")
        return None


def _event(kind: str, **fields: object) -> bytes:
    return f"event: {kind}\ndata: {json.dumps({'type': kind, **fields})}\n\n".encode()


def _reply(count: int) -> bytes:
    if count == 1:
        arguments = json.dumps({"cmd": LINE})
        item = {"type": "function_call", "id": "fc_1", "call_id": "call_1"}
        item |= {"name": "exec_command", "arguments": arguments, "status": "completed"}
    else:
        text = {"type": "output_text", "text": "done", "annotations": []}
        item = {"type": "message", "id": f"msg_{count}", "role": "assistant", "content": [text]}
    usage = {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}
    head = b"HTTP/1.1 200 OK\r\ncontent-type: text/event-stream\r\nconnection: close\r\n\r\n"
    return (
        head
        + _event("response.created", response={"id": f"resp_{count}"})
        + _event("response.output_item.done", output_index=0, item=item)
        + _event("response.completed", response={"id": f"resp_{count}", "usage": usage})
    )


@contextlib.asynccontextmanager
async def standin() -> AsyncIterator[int]:
    """A stand-in model on a free local port, for the probe's thread only:
    its first answer calls `ls`, every later one says "done"."""
    posts = 0

    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        nonlocal posts
        try:
            head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").lower()
            length = next(
                (
                    int(line[15:])
                    for line in head.split("\r\n")
                    if line.startswith("content-length:")
                ),
                0,
            )
            await reader.readexactly(length)
            if head.startswith("post ") and "/responses" in head.split("\r\n")[0]:
                posts += 1
                writer.write(_reply(posts))
            else:
                body = b'{"data": [], "models": []}'
                writer.write(b"HTTP/1.1 200 OK\r\ncontent-type: application/json\r\n")
                writer.write(
                    b"content-length: %d\r\nconnection: close\r\n\r\n%s" % (len(body), body)
                )
            await writer.drain()
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, ValueError, OSError):
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    try:
        yield server.sockets[0].getsockname()[1]
    finally:
        server.close()
        await server.wait_closed()


async def run(
    call: Callable[[str, dict], Awaitable[dict]], root: Path, keep: Callable[[Probe], None]
) -> None:
    """Probes through `call`, handing the probe to `keep` before its turn
    starts, so the turn's messages reach it; raises `Refused` unless Codex
    asked."""
    async with standin() as port:
        started = await call("thread/start", params(root, port))
        found = Probe(str((started.get("thread") or {}).get("id") or ""))
        keep(found)
        if found.thread:
            await call("turn/start", turn(found.thread))
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(found.ended.wait(), TIMEOUT)
    if said := found.verdict():
        raise checks.Refused(said)
