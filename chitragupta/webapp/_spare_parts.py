"""What the slow lane says and holds for one call, apart from the processes that serve it."""

import asyncio
import contextlib
import json
import subprocess
from collections.abc import Callable, Hashable, Iterable
from concurrent.futures import Future
from typing import Any, TypeVar

from fastapi import Request

from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor
from chitragupta.webapp._queue import Asked, Cost

T = TypeVar("T")

STOPPED = "The webapp is stopping; ask again once it is back."
ENDED = "The process running this call ended without an answer (exit code {code})."
DROPPED = (
    "The same command, with the same arguments, is already running or waiting, "
    "so this request was dropped and did not run. Ask again once the first has answered."
)
FULL = (
    "The queue of commands is full ({count} running or waiting), so this request "
    "did not run. Ask again once one of them has answered."
)
LEFT = "The page that asked left before the answer was ready."
HALTED = "Stopped before it finished; its report is as it was."


class Ended(Conflict):
    pass


# The page tells this and `Dropped` from any other conflict by `REASON`, never by the message.
class Full(Conflict):
    REASON = "queue_full"


class Stopped(Conflict):
    REASON = "stopped"


class Ticket:
    """One submitted call: who asked, and what a stop needs to reach it."""

    def __init__(self, asked: Asked) -> None:
        self.asked = asked
        self.stopped = False
        self.child: subprocess.Popen | None = None


# An input that ends is what a dead server looks like: the child ends what its call started.
def end_input(child: subprocess.Popen) -> None:
    with contextlib.suppress(OSError, ValueError):
        child.stdin.close()  # type: ignore[union-attr]


class Shared:
    """One call whose answer goes to everyone who asked for it while it ran."""

    def __init__(self, work: Future) -> None:
        self.work = work
        self.asking: set[Future] = set()


def pass_on(mine: Future, work: Future) -> None:
    if work.cancelled():
        mine.cancel()
    elif mine.set_running_or_notify_cancel():
        error = work.exception()
        if error is None:
            mine.set_result(work.result())
        else:
            mine.set_exception(error)


def _retrieved(future: asyncio.Future) -> None:
    if not future.cancelled():
        future.exception()


async def _left(request: Request) -> None:
    while (await request.receive())["type"] != "http.disconnect":
        pass


async def waited(request: Request, queued: Future, answer: "asyncio.Future[T]") -> T:
    """A client that leaves first drops the call if it has not started; a started call finishes and
    its answer is dropped. Never cancel `answer` itself: a write's bookkeeping must last until the
    call does.
    """
    answer.add_done_callback(_retrieved)
    left = asyncio.ensure_future(_left(request))
    try:
        done, _ = await asyncio.wait((answer, left), return_when=asyncio.FIRST_COMPLETED)
    finally:
        left.cancel()
        queued.cancel()
    # Not `answer.done()`: from Python 3.14 the cancel above reaches `answer` at once.
    if answer not in done:
        raise Conflict(LEFT)
    return answer.result()


def modules_of(builders: Iterable[Callable[..., Any]]) -> tuple[str, ...]:
    return tuple(sorted({builder.__module__ for builder in builders}))


def key(mode: str, fn: Callable[..., Any], kwargs: dict[str, Any]) -> tuple[str, str, str]:
    named = f"{fn.__module__}.{fn.__qualname__}"
    return mode, named, json.dumps(kwargs, sort_keys=True, default=str)


def begin(
    request: Request,
    mode: str,
    fn: Callable[..., T],
    /,
    cost: Cost = Cost.SLOW,
    **kwargs: Any,
) -> Future:
    _executor.refuse_if_moved(request.app.state.core)
    spares = request.app.state.spares
    return spares.submit(key(mode, fn, kwargs), fn, kwargs, cost=cost)


async def call(request: Request, mode: str, fn: Callable[..., T], /, **kwargs: Any) -> T:
    queued = begin(request, mode, fn, **kwargs)
    return await waited(request, queued, asyncio.wrap_future(queued))


async def confirm(request: Request, seen: Hashable, fn: Callable[..., T], /, **kwargs: Any) -> T:
    """`seen` stands for the files the answer is about: a call that read other bytes is not
    joined.
    """
    _executor.refuse_if_moved(request.app.state.core)
    spares = request.app.state.spares
    queued = spares.share((*key("confirm", fn, kwargs), seen), fn, kwargs)
    return await waited(request, queued, asyncio.wrap_future(queued))
