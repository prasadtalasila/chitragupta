import ctypes
import sys
import threading

import pytest
import pytest_timeout

ASYNC = sys.platform == "win32"
GRACE = 10.0


class TestTimedOut(BaseException):
    __test__ = False


def interrupt(thread_id, exc=TestTimedOut):
    ctypes.pythonapi.PyThreadState_SetAsyncExc(
        ctypes.c_ulong(thread_id), None if exc is None else ctypes.py_object(exc)
    )


class Timer:
    def __init__(
        self,
        item,
        settings,
        thread_id,
        *,
        grace=GRACE,
        raise_in=interrupt,
        fallback=pytest_timeout.timeout_timer,
    ):
        self.item, self.settings, self.thread_id = item, settings, thread_id
        self.grace, self.raise_in, self.fallback = grace, raise_in, fallback
        self.done = threading.Event()
        self.fired = False
        self.thread = threading.Thread(target=self.run, name=f"timeout {item.nodeid}", daemon=True)

    def start(self):
        self.thread.start()

    def run(self):
        if self.done.wait(self.settings.timeout):
            return
        self.fired = True
        self.raise_in(self.thread_id)
        if not self.done.wait(self.grace):
            self.fallback(self.item, self.settings)

    def cancel(self):
        self.done.set()
        self.thread.join()
        if self.fired:
            self.raise_in(self.thread_id, None)

    def reason(self):
        return f"timed out after {self.settings.timeout:g} s on Windows: {self.item.nodeid}"


KEY = pytest.StashKey[Timer]()


def set_timer(item, settings):
    if not ASYNC:
        return None
    timer = Timer(item, settings, threading.get_ident(), grace=GRACE)
    item.stash[KEY] = timer
    timer.start()
    return True


def cancel_timer(item):
    timer = item.stash.get(KEY, None)
    if timer is None:
        return None
    timer.cancel()
    return True


def fired(item):
    timer = item.stash.get(KEY, None)
    return timer is not None and timer.fired


def reason(item):
    return item.stash[KEY].reason()
