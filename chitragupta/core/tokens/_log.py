"""The token log: one JSON line per write, appended in a single os.write."""

import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from chitragupta.core import config

LOG_NAME = "tokens.jsonl"
VERSION = 1
# Windows locks are mandatory, so the lock sits past any real log's end, where no read lands.
LOCK_AT = 2**31 - 2
LOCK_WAIT = 5.0


def path() -> Path:
    return config.CONTENT_DIR / LOG_NAME


def append(line: dict, target: Path | None = None) -> None:
    """One os.write on an O_APPEND descriptor, so concurrent writers never interleave."""
    target = target or path()
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = (json.dumps({"v": VERSION, "ts": stamp, **line}, separators=(",", ":")) + "\n").encode()
    target.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0)
    fd = os.open(target, flags, 0o644)
    try:
        _write(fd, data)
    finally:
        os.close(fd)


def _write(fd: int, data: bytes) -> None:
    """Windows emulates O_APPEND as seek-then-write, so writers there take a lock first."""
    if sys.platform != "win32":
        os.write(fd, data)
        return
    import msvcrt  # pylint: disable=import-outside-toplevel,import-error

    os.lseek(fd, LOCK_AT, os.SEEK_SET)
    _lock(msvcrt, fd)
    try:
        os.write(fd, data)
    finally:
        os.lseek(fd, LOCK_AT, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)


def _lock(msvcrt, fd: int) -> None:
    """LK_LOCK sleeps a whole second between tries; polling keeps a contended write fast."""
    deadline = time.monotonic() + LOCK_WAIT
    while True:
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.001)
