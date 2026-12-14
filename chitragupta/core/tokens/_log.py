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


def size(target: Path | None = None) -> int:
    try:
        return (target or path()).stat().st_size
    except OSError:
        return 0


def _is_mark(raw: bytes, harness: str, session: str) -> bool:
    try:
        row = json.loads(raw)
    except ValueError:
        return False
    return (
        isinstance(row, dict)
        and row.get("kind") == "mark"
        and row.get("harness") == harness
        and row.get("session") == session
    )


def marked_since(harness: str, session: str, after: int, target: Path | None = None) -> bool:
    """Whether a mark for this session starts at or after byte `after`; a log shorter than
    `after` was replaced, so it is read whole."""
    target = target or path()
    try:
        handle = target.open("rb")
    except FileNotFoundError:
        return False
    with handle:
        if after <= size(target):
            handle.seek(after)
        return any(_is_mark(raw, harness, session) for raw in handle)


def append(line: dict, target: Path | None = None) -> None:
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    append_rows([{"v": VERSION, "ts": stamp, **line}], target)


def append_rows(rows: list[dict], target: Path | None = None) -> None:
    """Each row as it is, in one os.write on an O_APPEND descriptor, so concurrent
    writers never interleave."""
    target = target or path()
    data = "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows).encode()
    target.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0)
    fd = os.open(target, flags, 0o644)
    try:
        _write(fd, data)
    finally:
        os.close(fd)


def rows(target: Path | None = None) -> list[dict]:
    """Every line that parses as a JSON object; a torn or foreign line is skipped."""
    try:
        raw = (target or path()).read_bytes()
    except FileNotFoundError:
        return []
    found = []
    for line in raw.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            found.append(row)
    return found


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
