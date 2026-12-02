"""A harness process's pipes, the same for every adapter: one JSON message
a line on stdin, the end of stderr kept, and a stop that escalates."""

import asyncio
import contextlib
import json
from asyncio.subprocess import Process

STDERR_KEEP = 4096


async def tail(stream: asyncio.StreamReader) -> bytes:
    kept = b""
    while chunk := await stream.read(STDERR_KEEP):
        kept = (kept + chunk)[-STDERR_KEEP:]
    return kept


async def write(process: Process | None, message: dict) -> bool:
    """Writes one line; `False` when the process is gone or its pipe broke."""
    if process is None or process.stdin.is_closing():
        return False
    try:
        process.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
        await process.stdin.drain()
    except (BrokenPipeError, ConnectionResetError):
        return False
    return True


async def end(process: Process, grace: float) -> None:
    """Closes stdin, then terminates, then kills, waiting `grace` between."""
    steps = [process.stdin.close, process.terminate, process.kill]
    while True:
        with contextlib.suppress(ProcessLookupError):
            steps.pop(0)()
        try:
            await asyncio.wait_for(process.wait(), grace if steps else None)
            return
        except TimeoutError:
            pass
