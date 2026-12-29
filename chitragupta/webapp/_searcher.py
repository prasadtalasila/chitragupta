"""The search helper: one child that keeps the semantic models loaded, since loading them takes
seconds and a search a fraction of one. It answers one search at a time and ends when idle, when a
sync or enrich needs the GPU, and with the server.
"""

import asyncio
import contextlib
import subprocess
import sys
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from fastapi import Request

from chitragupta.core.draft.query import QueryRunPayload
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor, _jobs, _spare
from chitragupta.webapp._spare_worker import framed, read_frame

THREAD_NAME = "chitragupta-searcher"
WORKER = "from chitragupta.webapp._searcher_worker import main; main()"
IDLE = 600.0
TIMEOUT = 60.0
DIED = "The search helper stopped before it answered. Search again to start a new one."
SLOW = "The search took longer than 60 seconds and was stopped. Search again."

Spawn = Callable[[dict[str, str]], subprocess.Popen]


def start(env: dict[str, str]) -> subprocess.Popen:
    # -P: the working directory never shadows the package the server runs.
    return subprocess.Popen(
        [sys.executable, "-P", "-c", WORKER],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=env,
    )


def _timer(seconds: float, act: Callable[[], None]) -> threading.Timer:
    timer = threading.Timer(seconds, act)
    timer.name, timer.daemon = f"{THREAD_NAME}-timer", True
    timer.start()
    return timer


def _closed(child: subprocess.Popen) -> None:
    for pipe in (child.stdin, child.stdout):
        # Closing flushes, and the reader is gone.
        with contextlib.suppress(OSError):
            pipe.close()  # type: ignore[union-attr]


def _asked(child: subprocess.Popen, kwargs: dict[str, Any]) -> tuple[str, Any] | None:
    try:
        child.stdin.write(framed(kwargs))  # type: ignore[union-attr]
        child.stdin.flush()  # type: ignore[union-attr]
        return read_frame(child.stdout)  # type: ignore[arg-type]
    except OSError:
        return None


class Searcher:
    def __init__(self, spawn: Spawn = start, idle: float = IDLE, timeout: float = TIMEOUT) -> None:
        # One thread, so searches wait their turn in order.
        self._lane = ThreadPoolExecutor(max_workers=1, thread_name_prefix=THREAD_NAME)
        self._spawn, self._idle, self._timeout = spawn, idle, timeout
        self._lock = threading.Lock()
        self._child: subprocess.Popen | None = None
        self._env: dict[str, str] = {}
        self._busy = self._stopped = False
        self._resting: threading.Timer | None = None

    async def run(self, request: Request, kwargs: dict[str, Any]) -> QueryRunPayload:
        _executor.refuse_if_moved(request.app.state.core)
        if self._stopped:
            raise Conflict(_spare.STOPPED)
        queued = self._lane.submit(self._serve, kwargs)
        return await _spare.waited(request, queued, asyncio.wrap_future(queued))

    def _serve(self, kwargs: dict[str, Any]) -> QueryRunPayload:
        child = self._take()
        slow = threading.Event()

        def stop() -> None:
            slow.set()
            child.kill()

        timer = _timer(self._timeout, stop)
        answer = None
        try:
            answer = _asked(child, kwargs)
        finally:
            timer.cancel()
            self._rest(child, answered=answer is not None)
        if answer is None:
            raise Conflict(SLOW if slow.is_set() else DIED)
        kind, value = answer
        if kind == "raised":
            raise _spare.rebuilt(*value)
        return value

    def _take(self) -> subprocess.Popen:
        env = _jobs.environment()
        with self._lock:
            if self._stopped:
                raise Conflict(_spare.STOPPED)
            if self._child is None or self._child.poll() is not None or self._env != env:
                self._end()
                self._child, self._env = self._spawn(env), env
            if self._resting is not None:
                self._resting.cancel()
            self._busy = True
            return self._child

    def _rest(self, child: subprocess.Popen, *, answered: bool) -> None:
        with self._lock:
            self._busy = False
            if child is not self._child:
                _closed(child)
            elif answered:
                self._resting = _timer(self._idle, self._idled)
            else:
                # A child whose pipe closed may not have exited yet: `_take` would use it again.
                self._end()

    def _idled(self) -> None:
        with self._lock:
            if not self._busy:
                self._end()

    def _end(self) -> None:
        child, self._child = self._child, None
        if self._resting is not None:
            self._resting.cancel()
            self._resting = None
        if child is None:
            return
        child.kill()
        child.wait()
        # A running search still reads these; `_rest` closes them after it.
        if not self._busy:
            _closed(child)

    def release(self) -> None:
        """Ends the child; the next search starts another."""
        with self._lock:
            self._end()

    def close(self) -> None:
        with self._lock:
            self._stopped = True
            self._end()
        self._lane.shutdown(wait=False, cancel_futures=True)
