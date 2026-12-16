"""An exclusive, non-blocking OS file lock that the kernel drops when its holder dies."""

import contextlib
import errno
import os
import sys
from collections.abc import Iterator
from pathlib import Path


class Busy(Exception):
    """Another open file description already holds the lock."""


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


def _open(path: Path, create: bool) -> int:
    flags = os.O_RDWR | getattr(os, "O_BINARY", 0) | (os.O_CREAT if create else 0)
    return os.open(path, flags, 0o644)


@contextlib.contextmanager
def held(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = _open(path, True)
    try:
        _take(fd)
        yield
    finally:
        os.close(fd)


def is_held(path: Path) -> bool:
    try:
        fd = _open(path, False)
    except FileNotFoundError:
        return False
    try:
        _take(fd)
    except Busy:
        return True
    finally:
        os.close(fd)
    return False
