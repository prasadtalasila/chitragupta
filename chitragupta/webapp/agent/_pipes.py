"""A harness process's pipes, the same for every adapter: one JSON message a line on stdin, the end
of stderr kept, and a stop that escalates.
"""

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
    if process is None or process.stdin.is_closing():
        return False
    try:
        process.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
        await process.stdin.drain()
    except (BrokenPipeError, ConnectionResetError):
        return False
    return True


async def end(process: Process, grace: float) -> None:
    steps = [process.stdin.close, process.terminate, process.kill]
    while True:
        with contextlib.suppress(ProcessLookupError):
            steps.pop(0)()
        try:
            await asyncio.wait_for(process.wait(), grace if steps else None)
            return
        except TimeoutError:
            pass


async def line(stream: asyncio.StreamReader) -> bytes | None:
    """None for a line past the stream's limit, all of it skipped: `readline` drops only what has
    arrived, and the rest would come as a line of its own.
    """
    too_long = False
    while True:
        try:
            found = await stream.readuntil(b"\n")
        except asyncio.IncompleteReadError as end:
            found = end.partial
        except asyncio.LimitOverrunError as over:
            too_long = True
            await stream.readexactly(over.consumed)
            continue
        return None if too_long else found
