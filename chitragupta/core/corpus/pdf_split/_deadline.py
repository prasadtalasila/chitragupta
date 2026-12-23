"""Stopping a piece that runs too long. Docling's own `document_timeout` is not checked during
formula recognition, which is most of a slow piece, so the limit is enforced from outside.
"""

import ctypes
import threading
import time
from collections.abc import Callable
from typing import Any

from chitragupta.core import config

_SHARE_OF_TIMEOUT = 4

# Asked again in case the first landed where Python discards exceptions (a `__del__`). Longer than
# docling's cleanup, 15s for each stuck stage in turn, or a second one would leave its threads
# running and the worker unable to exit.
_ASK_AGAIN_SECONDS = 120.0


class Overran(BaseException):
    """Not an `Exception`: docling catches those and reports its own failure."""


def piece_limit() -> float | None:
    timeouts = [t for t in (config.PARSER_STALL_TIMEOUT, config.PARSER_DOCUMENT_TIMEOUT) if t]
    return min(timeouts) / _SHARE_OF_TIMEOUT if timeouts else None


class _Watch:
    def __init__(self, seconds: float) -> None:
        self._target = threading.get_ident()
        self._seconds = seconds
        self._lock = threading.Lock()
        self._over = threading.Event()
        self._thread = threading.Thread(target=self._wait, name="piece-deadline", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _wait(self) -> None:
        pause = self._seconds
        while not self._over.wait(pause):
            with self._lock:
                if not self._over.is_set():
                    # Not a signal: Windows has no SIGALRM.
                    ctypes.pythonapi.PyThreadState_SetAsyncExc(
                        ctypes.c_ulong(self._target), ctypes.py_object(Overran)
                    )
            pause = _ASK_AGAIN_SECONDS

    def stop(self) -> None:
        with self._lock:
            self._over.set()
        # An exception already asked for arrives here, inside `within`'s `try`, not in the caller.
        time.sleep(0)


def within(seconds: float | None, work: Callable[[], Any]) -> Any:
    """`work()`, or `Overran` raised in this thread once `seconds` have passed."""
    if seconds is None:
        return work()
    watch = _Watch(seconds)
    try:
        watch.start()
        return work()
    finally:
        try:
            watch.stop()
        except Overran:
            watch.stop()
            raise
