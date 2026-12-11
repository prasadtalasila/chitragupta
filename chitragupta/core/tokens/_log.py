"""The token log: one JSON line per write, appended in a single os.write."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from chitragupta.core import config

LOG_NAME = "tokens.jsonl"
VERSION = 1


def path() -> Path:
    return config.CONTENT_DIR / LOG_NAME


def append(line: dict, target: Path | None = None) -> None:
    """One os.write on an O_APPEND descriptor, so concurrent writers never interleave."""
    target = target or path()
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = (json.dumps({"v": VERSION, "ts": stamp, **line}, separators=(",", ":")) + "\n").encode()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(target, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)
