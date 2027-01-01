"""The slow verbs' lane: each call runs in a fresh process that serves it and exits, so a quick call
on the core executor never waits behind it and no memo outlives a call. The lane's threads only wait
on children: never run a core call on them.
"""

import functools
import subprocess
import threading
import time
from collections.abc import Callable, Hashable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, TypeVar


from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _jobs
from chitragupta.webapp._queue import Asked, Cost, RunQueue
from chitragupta.webapp._runs import Dropped
from chitragupta.webapp._spare_child import asked_of, rebuilt, start
from chitragupta.webapp._spare_parts import (
    DROPPED,
    ENDED,
    FULL,
    HALTED,
    LEFT,
    STOPPED,
    Ended,
    Full,
    Shared,
    Stopped,
    Ticket,
    begin,
    call,
    confirm,
    key,
    modules_of,
    end_input,
    pass_on,
    waited,
)

# Passed on: the routes reach the lane through this module.
__all__ = ["LEFT", "call", "confirm", "key", "begin", "modules_of", "waited", "Spares"]

THREAD_NAME = "chitragupta-spare"
# Beyond one call a worker, at most this many of a person's wait: every slow route of one draft.
QUEUED = 8
# Automatic calls are counted apart, so they never fill the room a person's calls need.
AUTOMATIC_QUEUED = 8
# Confirmations have slots of their own: a dialog never waits behind a slow command.
CONFIRMING = 2
# Seconds all children together get to end their own calls when the lane closes, before a kill.
GRACE = 5.0
T = TypeVar("T")
Spawn = Callable[[tuple[str, ...], dict[str, str]], subprocess.Popen]


class Spares:
    def __init__(
        self,
        warm: tuple[str, ...],
        spawn: Spawn = start,
        workers: int = 3,
        slow_workers: int = 2,
    ) -> None:
        self.lanes = RunQueue(workers, slow_workers, THREAD_NAME)
        self._workers = workers
        self.confirming = ThreadPoolExecutor(
            max_workers=CONFIRMING, thread_name_prefix=f"{THREAD_NAME}-confirm"
        )
        self._shared: dict[Hashable, Shared] = {}
        self._warm = warm
        self._spawn = spawn
        self._lock = threading.Lock()
        self._ready: list[tuple[subprocess.Popen, dict[str, str]]] = []
        self._running: set[subprocess.Popen] = set()
        self._keys: dict[Hashable, Ticket] = {}
        self._tickets: dict[Future, Ticket] = {}
        self._serving = threading.local()
        self._closed = False

    def prime(self) -> None:
        env = _jobs.environment()
        with self._lock:
            if not self._closed:
                self._fill(env)

    # Only under the lock.
    def _fill(self, env: dict[str, str]) -> None:
        while len(self._ready) < self._workers:
            self._ready.append((self._spawn(self._warm, env), env))

    # A spare started under another environment (PATH, the project) would
    # not answer as a call started now would: it is ended, not used.
    def _take(self) -> subprocess.Popen:
        env = _jobs.environment()
        taken, unfit = None, []
        with self._lock:
            if self._closed:
                raise Conflict(STOPPED)
            while self._ready and taken is None:
                child, started_under = self._ready.pop(0)
                if child.poll() is None and started_under == env:
                    taken = child
                else:
                    unfit.append(child)
            taken = taken or self._spawn(self._warm, env)
            self._fill(env)
            self._running.add(taken)
        for child in unfit:
            child.kill()
            child.wait()
        return taken

    def run(self, fn: Callable[..., T], kwargs: dict[str, Any]) -> T:
        child = self._take()
        # Only a submitted call has one: a confirmation is a read, and is never stopped.
        ticket = getattr(self._serving, "ticket", None)
        self._hand(child, ticket)
        try:
            answer = asked_of(child, (fn.__module__, fn.__qualname__, kwargs))
        finally:
            with self._lock:
                self._running.discard(child)
        if answer is None:
            if ticket and ticket.stopped:
                raise Stopped(HALTED)
            raise Ended(ENDED.format(code=child.returncode))
        kind, value = answer
        if kind == "raised":
            raise rebuilt(*value)
        return value

    def _hand(self, child: subprocess.Popen, ticket: Ticket | None) -> None:
        if ticket is None:
            return
        with self._lock:
            ticket.child = child
            stopped = ticket.stopped
        if stopped:
            end_input(child)

    def stop(self, queued: Future) -> bool:
        """A waiting call never runs; a running one loses its process. False once it has
        answered. An answer that is already on its way still wins.
        """
        with self._lock:
            ticket = self._tickets.get(queued)
            if ticket is None or queued.done():
                return False
            ticket.stopped = True
            child = ticket.child
        if not self.lanes.withdraw(queued, Stopped(HALTED)) and child:
            end_input(child)
        return True

    def submit(
        self,
        called: Hashable,
        fn: Callable[..., T],
        kwargs: dict[str, Any],
        cost: Cost = Cost.SLOW,
        asked: Asked = Asked.PERSON,
    ) -> Future:
        """Refused while an identical call (`called`) runs or waits, and past the bound. Cancelling
        the future before a worker takes it drops it unrun.
        """
        with self._lock:
            if self._closed:
                raise Conflict(STOPPED)
            if called in self._keys:
                raise Dropped(DROPPED)
            self._refuse_past_the_bound(asked)
            self._keys[called] = ticket = Ticket(asked)
        try:
            queued = self.lanes.submit(
                self._serve, called, ticket, fn, kwargs, cost=cost, asked=asked
            )
        except RuntimeError:
            self._forget(called, ticket)
            raise Conflict(STOPPED) from None
        with self._lock:
            self._tickets[queued] = ticket
        queued.add_done_callback(functools.partial(self._forget, called, ticket))
        return queued

    # Only under the lock.
    def _refuse_past_the_bound(self, asked: Asked) -> None:
        count = sum(each.asked is asked for each in self._keys.values())
        bound = AUTOMATIC_QUEUED if asked is Asked.AUTOMATIC else self._workers + QUEUED
        if count >= bound:
            raise Full(FULL.format(count=count))

    # The key is freed before the answer is set, so a caller that has its
    # answer may ask again at once; the done callback frees a cancelled one.
    def _serve(
        self,
        called: Hashable,
        ticket: Ticket,
        fn: Callable[..., T],
        kwargs: dict[str, Any],
    ) -> T:
        try:
            self._serving.ticket = ticket
            return self.run(fn, kwargs)
        finally:
            self._serving.ticket = None
            self._forget(called, ticket)

    def _forget(self, called: Hashable, ticket: Ticket, done: Future | None = None) -> None:
        with self._lock:
            # Only its own: the same call may have been asked again since.
            if self._keys.get(called) is ticket:
                del self._keys[called]
            if done is not None:
                self._tickets.pop(done, None)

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
                found = Shared(self.confirming.submit(self.run, fn, kwargs))
                self._shared[called] = found
            mine: Future = Future()
            found.asking.add(mine)
        # Never under the lock: a callback of a finished future runs here, and takes it.
        found.work.add_done_callback(functools.partial(self._answered, called, found))
        found.work.add_done_callback(functools.partial(pass_on, mine))
        mine.add_done_callback(functools.partial(self._stopped_asking, called, found))
        return mine

    def _answered(self, called: Hashable, found: Shared, _work: Future) -> None:
        with self._lock:
            if self._shared.get(called) is found:
                del self._shared[called]

    # A started call stays to be joined, though everyone who asked has left; a waiting one is
    # dropped.
    def _stopped_asking(self, called: Hashable, found: Shared, mine: Future) -> None:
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
            children = [*self._running, *(child for child, _ in self._ready)]
            self._ready = []
        # First, so no waiting call is started on the way down.
        self.lanes.shutdown()
        for child in children:
            end_input(child)
        deadline = time.monotonic() + GRACE
        for child in children:
            try:
                child.wait(timeout=max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        self.confirming.shutdown(wait=False, cancel_futures=True)
