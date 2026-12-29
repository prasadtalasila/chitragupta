"""An exclusive, non-blocking OS file lock that the kernel drops when its holder dies."""

import contextlib
import errno
import os
import sys
import time
from collections.abc import Iterator
from pathlib import Path


class Busy(Exception):
    pass


def _take_windows(fd: int) -> None:
    import msvcrt  # pylint: disable=import-outside-toplevel,import-error

    os.lseek(fd, 0, os.SEEK_SET)
    try:
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    except OSError as exc:
        raise Busy from exc


def _take_posix(fd: int) -> None:  # pragma: no cover-windows
    import fcntl  # pylint: disable=import-outside-toplevel

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno not in (errno.EACCES, errno.EAGAIN):
            raise
        raise Busy from exc


def _take(fd: int) -> None:
    if sys.platform == "win32":
        _take_windows(fd)
    else:  # pragma: no cover-windows
        _take_posix(fd)


# `is_held` probes by taking the lock, so a probe can hold it for an instant: one retry after this
# many seconds tells that apart from a real holder.
RETRY_AFTER = 0.02


def _pause() -> None:
    time.sleep(RETRY_AFTER)


def _take_or_retry(fd: int) -> None:
    try:
        _take(fd)
    except Busy:
        _pause()
        _take(fd)


def _open(path: Path, create: bool) -> int:
    flags = os.O_RDWR | getattr(os, "O_BINARY", 0) | (os.O_CREAT if create else 0)
    return os.open(path, flags, 0o644)


@contextlib.contextmanager
def held(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = _open(path, True)
    try:
        _take_or_retry(fd)
        yield
    finally:
        os.close(fd)


@contextlib.contextmanager
def waited(path: Path, seconds: float) -> Iterator[None]:
    until = time.monotonic() + seconds
    with contextlib.ExitStack() as stack:
        while True:
            try:
                stack.enter_context(held(path))
                break
            except Busy:
                if time.monotonic() > until:
                    raise
                time.sleep(0.05)
        yield


def is_held(path: Path) -> bool:
    try:
        fd = _open(path, False)
    except FileNotFoundError:
        return False
    try:
        _take_or_retry(fd)
    except Busy:
        return True
    finally:
        os.close(fd)
    return False
