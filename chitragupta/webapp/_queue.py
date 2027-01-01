"""The order the webapp's worker calls start in. A person's call goes before an automatic one, and
slow calls are capped below the number of workers, so a quick one never waits behind them all.
"""

import bisect
import itertools
import threading
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Any, TypeVar

T = TypeVar("T")


class Asked(IntEnum):
    PERSON = 0
    AUTOMATIC = 1


class Cost(Enum):
    QUICK = "quick"
    SLOW = "slow"


@dataclass(order=True)
class _Call:
    asked: Asked
    arrived: int
    cost: Cost = field(compare=False)
    future: Future = field(compare=False)
    fn: Callable[..., Any] = field(compare=False)
    args: tuple = field(compare=False)

    def run(self) -> None:
        if not self.future.set_running_or_notify_cancel():
            return
        try:
            result = self.fn(*self.args)
        except BaseException as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            self.future.set_exception(exc)
        else:
            self.future.set_result(result)


class RunQueue:
    def __init__(self, workers: int, slow_workers: int, name: str) -> None:
        self._workers = workers
        self._slow_workers = slow_workers
        self._name = name
        self._changed = threading.Condition()
        self._waiting: list[_Call] = []
        self._arrivals = itertools.count()
        self._slow = 0
        self._started = False
        self._closed = False

    def submit(
        self,
        fn: Callable[..., T],
        *args: object,
        cost: Cost = Cost.SLOW,
        asked: Asked = Asked.PERSON,
    ) -> "Future[T]":
        future: Future = Future()
        with self._changed:
            if self._closed:
                raise RuntimeError("cannot submit after shutdown")
            self._start()
            bisect.insort(self._waiting, _Call(asked, next(self._arrivals), cost, future, fn, args))
            self._changed.notify()
        return future

    def withdraw(self, future: Future, error: BaseException) -> bool:
        """Fails a call still waiting with `error`; False once a worker has taken it."""
        with self._changed:
            held = [call for call in self._waiting if call.future is future]
            if not held:
                return False
            self._waiting.remove(held[0])
        if future.set_running_or_notify_cancel():
            future.set_exception(error)
        return True

    # Daemon: a worker only waits on a child, which ends once this process closes its input.
    def _start(self) -> None:
        if self._started:
            return
        self._started = True
        for number in range(self._workers):
            threading.Thread(target=self._work, name=f"{self._name}_{number}", daemon=True).start()

    # The first that may start, not merely the head: a slow head never holds a quick call back.
    def _next(self) -> _Call | None:
        for place, call in enumerate(self._waiting):
            if call.cost is Cost.QUICK or self._slow < self._slow_workers:
                self._slow += call.cost is Cost.SLOW
                return self._waiting.pop(place)
        return None

    def _work(self) -> None:
        while True:
            with self._changed:
                while (call := self._next()) is None:
                    if self._closed:
                        return
                    self._changed.wait()
            try:
                call.run()
            finally:
                if call.cost is Cost.SLOW:
                    with self._changed:
                        self._slow -= 1
                        self._changed.notify_all()

    def shutdown(self) -> None:
        """Cancels every waiting call and waits for none."""
        with self._changed:
            self._closed = True
            waiting, self._waiting = self._waiting, []
            self._changed.notify_all()
        for call in waiting:
            call.future.cancel()
            call.future.set_running_or_notify_cancel()
