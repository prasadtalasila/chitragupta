"""The slow reads' lane (#1403): each runs in a fresh process that serves
one call and exits, so a quick read on the core executor never waits behind
it and no memo outlives a call. One process is always started ahead, ready
for the next slow read. The lane's threads only wait on children: never
run a core call on them."""

import asyncio
import importlib
import pickle
import subprocess
import sys
import threading
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypeVar

from fastapi import Request

from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor, _jobs

THREAD_NAME = "chitragupta-spare"
# By -c, not -m: no submodule carries a __main__ block (docs/ARCHITECTURE.md).
WORKER = "import sys; from chitragupta.webapp._spare_worker import main; main(sys.argv[1:])"
# At most this many slow reads run at once; a third waits for a slot.
SLOTS = 2
STOPPED = "The webapp is stopping; ask again once it is back."
ENDED = "The process running this read ended without an answer (exit code {code})."

T = TypeVar("T")


class Ended(RuntimeError):
    pass


def rebuilt(module: str, name: str, args: tuple, state: dict[str, Any]) -> BaseException:
    kind = importlib.import_module(module)
    for part in name.split("."):
        kind = getattr(kind, part)
    exc = kind.__new__(kind, *args)
    exc.args = args
    exc.__dict__.update(state)
    return exc


def start(warm: tuple[str, ...]) -> subprocess.Popen:
    # -P: the working directory never shadows the package the server runs.
    return subprocess.Popen(
        [sys.executable, "-P", "-c", WORKER, *warm],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=_jobs.environment(),
    )


def modules_of(builders: Iterable[Callable[..., Any]]) -> tuple[str, ...]:
    return tuple(sorted({builder.__module__ for builder in builders}))


class Spares:
    def __init__(
        self, warm: tuple[str, ...], spawn: Callable[[tuple[str, ...]], subprocess.Popen] = start
    ) -> None:
        self.lanes = ThreadPoolExecutor(max_workers=SLOTS, thread_name_prefix=THREAD_NAME)
        self._warm = warm
        self._spawn = spawn
        self._lock = threading.Lock()
        self._ready: subprocess.Popen | None = None
        self._running: set[subprocess.Popen] = set()
        self._closed = False

    def prime(self) -> None:
        with self._lock:
            if not self._closed and self._ready is None:
                self._ready = self._spawn(self._warm)

    def _take(self) -> subprocess.Popen:
        with self._lock:
            if self._closed:
                raise Conflict(STOPPED)
            ready = self._ready
            taken = ready if ready is not None and ready.poll() is None else self._spawn(self._warm)
            self._ready = self._spawn(self._warm)
            self._running.add(taken)
            return taken

    def run(self, fn: Callable[..., T], kwargs: dict[str, Any]) -> T:
        child = self._take()
        try:
            sent = pickle.dumps((fn.__module__, fn.__qualname__, kwargs))
            out, _ = child.communicate(sent)
        finally:
            with self._lock:
                self._running.discard(child)
        if not out:
            raise Ended(ENDED.format(code=child.returncode))
        kind, value = pickle.loads(out)
        if kind == "raised":
            raise rebuilt(*value)
        return value

    def close(self) -> None:
        with self._lock:
            self._closed = True
            children = [*self._running, *filter(None, [self._ready])]
            self._ready = None
        for child in children:
            child.kill()
            child.wait()
        self.lanes.shutdown(wait=False, cancel_futures=True)


def begin(request: Request, fn: Callable[..., T], /, **kwargs: Any) -> "asyncio.Future[T]":
    _executor.refuse_if_moved(request.app.state.core)
    spares: Spares = request.app.state.spares
    return asyncio.wrap_future(spares.lanes.submit(spares.run, fn, kwargs))


async def call(request: Request, fn: Callable[..., T], /, **kwargs: Any) -> T:
    # Shielded, as the core's: a caller that leaves gets the call finished and dropped.
    return await asyncio.shield(begin(request, fn, **kwargs))
