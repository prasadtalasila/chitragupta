"""The token log: one JSON line per write."""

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
        and row.get("agent") is None
    )


def marked_since(harness: str, session: str, after: int, target: Path | None = None) -> bool:
    """A log shorter than `after` was replaced, so it is read whole."""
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
    """One os.write on an O_APPEND descriptor, so concurrent writers never interleave."""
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
    """A torn or foreign line is skipped."""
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


def open_start(
    harness: str, session: str, agent: str | None, target: Path | None = None
) -> str | None:
    """The draft of this caller's latest start, or None once a mark followed it."""
    caller = (harness, session, agent)
    for row in reversed(rows(target)):
        if (row.get("harness"), row.get("session"), row.get("agent")) != caller:
            continue
        if row.get("kind") in ("mark", "start"):
            return row.get("draft") if row["kind"] == "start" else None
    return None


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
