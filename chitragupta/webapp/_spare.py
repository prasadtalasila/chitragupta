"""The slow verbs' lane: each call runs in a fresh process that serves it and exits, so a quick call
on the core executor never waits behind it and no memo outlives a call. The lane's threads only wait
on children: never run a core call on them.
"""

import asyncio
import functools
import importlib
import contextlib
import json
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Hashable, Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, TypeVar

from fastapi import Request

from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor, _jobs
from chitragupta.webapp._spare_worker import framed, read_frame

THREAD_NAME = "chitragupta-spare"
# By -c, not -m: no submodule carries a __main__ block (docs/ARCHITECTURE.md).
WORKER = "import sys; from chitragupta.webapp._spare_worker import main; main(sys.argv[1:])"
# At most this many slow calls run at once; the rest wait for a slot.
SLOTS = 2
# At most this many wait: room for every slow route of one draft at once.
QUEUED = 8
# Confirmations have slots of their own: a dialog never waits behind a slow command.
CONFIRMING = 2
# Seconds all children together get to end their own calls when the lane closes, before a kill.
GRACE = 5.0
STOPPED = "The webapp is stopping; ask again once it is back."
ENDED = "The process running this call ended without an answer (exit code {code})."
DROPPED = (
    "The same command, with the same arguments, is already running or waiting, "
    "so this request was dropped and did not run. Ask again once the first has answered."
)
FULL = (
    "The queue of slow commands is full ({count} running or waiting), so this request "
    "did not run. Ask again once one of them has answered."
)
LEFT = "The page that asked left before the answer was ready."

T = TypeVar("T")
Spawn = Callable[[tuple[str, ...], dict[str, str]], subprocess.Popen]


class Ended(Conflict):
    pass


# The page tells these two from any other conflict by `REASON`, never by the message.
class Dropped(Conflict):
    REASON = "busy"
    http_status = 503


class Full(Conflict):
    REASON = "queue_full"


def rebuilt(module: str, name: str, args: tuple, state: dict[str, Any]) -> BaseException:
    kind = importlib.import_module(module)
    for part in name.split("."):
        kind = getattr(kind, part)
    exc = kind.__new__(kind, *args)
    exc.args = args
    exc.__dict__.update(state)
    return exc


def _asked(child: subprocess.Popen, request: tuple[str, str, dict[str, Any]]) -> Any | None:
    # Stdin stays open until the answer is read: a child whose input ends first knows its server is
    # gone, and ends itself.
    try:
        child.stdin.write(framed(request))  # type: ignore[union-attr]
        child.stdin.flush()  # type: ignore[union-attr]
        return read_frame(child.stdout)  # type: ignore[arg-type]
    except (OSError, ValueError):
        return None
    finally:
        with contextlib.suppress(OSError):
            child.stdin.close()  # type: ignore[union-attr]
        child.stdout.close()  # type: ignore[union-attr]
        child.wait()


def start(warm: tuple[str, ...], env: dict[str, str]) -> subprocess.Popen:
    # -P: the working directory never shadows the package the server runs.
    return subprocess.Popen(
        [sys.executable, "-P", "-c", WORKER, *warm],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=env,
    )


class _Shared:
    """One call whose answer goes to everyone who asked for it while it ran."""

    def __init__(self, work: Future) -> None:
        self.work = work
        self.asking: set[Future] = set()


def _pass_on(mine: Future, work: Future) -> None:
    if work.cancelled():
        mine.cancel()
    elif mine.set_running_or_notify_cancel():
        error = work.exception()
        if error is None:
            mine.set_result(work.result())
        else:
            mine.set_exception(error)


def modules_of(builders: Iterable[Callable[..., Any]]) -> tuple[str, ...]:
    return tuple(sorted({builder.__module__ for builder in builders}))


def key(mode: str, fn: Callable[..., Any], kwargs: dict[str, Any]) -> tuple[str, str, str]:
    named = f"{fn.__module__}.{fn.__qualname__}"
    return mode, named, json.dumps(kwargs, sort_keys=True, default=str)


class Spares:
    def __init__(self, warm: tuple[str, ...], spawn: Spawn = start) -> None:
        self.lanes = ThreadPoolExecutor(max_workers=SLOTS, thread_name_prefix=THREAD_NAME)
        self.confirming = ThreadPoolExecutor(
            max_workers=CONFIRMING, thread_name_prefix=f"{THREAD_NAME}-confirm"
        )
        self._shared: dict[Hashable, _Shared] = {}
        self._warm = warm
        self._spawn = spawn
        self._lock = threading.Lock()
        self._ready: subprocess.Popen | None = None
        self._ready_env: dict[str, str] | None = None
        self._running: set[subprocess.Popen] = set()
        self._keys: set[Hashable] = set()
        self._closed = False

    def prime(self) -> None:
        env = _jobs.environment()
        with self._lock:
            if not self._closed and self._ready is None:
                self._ready, self._ready_env = self._spawn(self._warm, env), env

    # A spare started under another environment (PATH, the project) would
    # not answer as a call started now would: it is ended, not used.
    def _take(self) -> subprocess.Popen:
        env = _jobs.environment()
        with self._lock:
            if self._closed:
                raise Conflict(STOPPED)
            ready, stale = self._ready, None
            if ready is not None and ready.poll() is None and self._ready_env == env:
                taken = ready
            else:
                taken, stale = self._spawn(self._warm, env), ready
            self._ready, self._ready_env = self._spawn(self._warm, env), env
            self._running.add(taken)
        if stale is not None:
            stale.kill()
            stale.wait()
        return taken

    def run(self, fn: Callable[..., T], kwargs: dict[str, Any]) -> T:
        child = self._take()
        try:
            answer = _asked(child, (fn.__module__, fn.__qualname__, kwargs))
        finally:
            with self._lock:
                self._running.discard(child)
        if answer is None:
            raise Ended(ENDED.format(code=child.returncode))
        kind, value = answer
        if kind == "raised":
            raise rebuilt(*value)
        return value

    def submit(self, called: Hashable, fn: Callable[..., T], kwargs: dict[str, Any]) -> Future:
        """Refused while an identical call (`called`) runs or waits, and past the bound. Cancelling
        the future before its slot frees drops it unrun.
        """
        with self._lock:
            if self._closed:
                raise Conflict(STOPPED)
            if called in self._keys:
                raise Dropped(DROPPED)
            if len(self._keys) >= SLOTS + QUEUED:
                raise Full(FULL.format(count=len(self._keys)))
            self._keys.add(called)
        queued = self.lanes.submit(self._serve, called, fn, kwargs)
        queued.add_done_callback(functools.partial(self._forget, called))
        return queued

    # The key is freed before the answer is set, so a caller that has its
    # answer may ask again at once; the done callback frees a cancelled one.
    def _serve(self, called: Hashable, fn: Callable[..., T], kwargs: dict[str, Any]) -> T:
        try:
            return self.run(fn, kwargs)
        finally:
            self._forget(called)

    def _forget(self, called: Hashable, _future: Future | None = None) -> None:
        with self._lock:
            self._keys.discard(called)

    def share(self, called: Hashable, fn: Callable[..., T], kwargs: dict[str, Any]) -> Future:
        """Joins an identical call (`called`) that is running or waiting. Only for a call that
        writes nothing, with all its answer depends on in `called`.
        """
        with self._lock:
            if self._closed:
                raise Conflict(STOPPED)
            found = self._shared.get(called)
            if found is None:
                if len(self._shared) >= CONFIRMING + QUEUED:
                    raise Full(FULL.format(count=len(self._shared)))
                found = _Shared(self.confirming.submit(self.run, fn, kwargs))
                self._shared[called] = found
            mine: Future = Future()
            found.asking.add(mine)
        # Never under the lock: a callback of a finished future runs here, and takes it.
        found.work.add_done_callback(functools.partial(self._answered, called, found))
        found.work.add_done_callback(functools.partial(_pass_on, mine))
        mine.add_done_callback(functools.partial(self._stopped_asking, called, found))
        return mine

    def _answered(self, called: Hashable, found: _Shared, _work: Future) -> None:
        with self._lock:
            if self._shared.get(called) is found:
                del self._shared[called]

    # A started call stays to be joined, though everyone who asked has left; a waiting one is
    # dropped.
    def _stopped_asking(self, called: Hashable, found: _Shared, mine: Future) -> None:
        with self._lock:
            found.asking.discard(mine)
            unwanted = not found.asking and not found.work.running() and not found.work.done()
            if unwanted and self._shared.get(called) is found:
                del self._shared[called]
        if unwanted:
            found.work.cancel()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            children = [*self._running, *filter(None, [self._ready])]
            self._ready = None
        # An input that ends is what a dead server looks like: the child ends what its call started.
        for child in children:
            with contextlib.suppress(OSError, ValueError):
                child.stdin.close()  # type: ignore[union-attr]
        deadline = time.monotonic() + GRACE
        for child in children:
            try:
                child.wait(timeout=max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        self.lanes.shutdown(wait=False, cancel_futures=True)
        self.confirming.shutdown(wait=False, cancel_futures=True)


def begin(request: Request, mode: str, fn: Callable[..., T], /, **kwargs: Any) -> Future:
    _executor.refuse_if_moved(request.app.state.core)
    spares: Spares = request.app.state.spares
    return spares.submit(key(mode, fn, kwargs), fn, kwargs)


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


async def call(request: Request, mode: str, fn: Callable[..., T], /, **kwargs: Any) -> T:
    queued = begin(request, mode, fn, **kwargs)
    return await waited(request, queued, asyncio.wrap_future(queued))


async def confirm(request: Request, seen: Hashable, fn: Callable[..., T], /, **kwargs: Any) -> T:
    """`seen` stands for the files the answer is about: a call that read other bytes is not
    joined.
    """
    _executor.refuse_if_moved(request.app.state.core)
    spares: Spares = request.app.state.spares
    queued = spares.share((*key("confirm", fn, kwargs), seen), fn, kwargs)
    return await waited(request, queued, asyncio.wrap_future(queued))
