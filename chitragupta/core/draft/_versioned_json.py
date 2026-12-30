"""A small JSON file with a version at `v`: read, written whole, and changed under a lock. Each
store says what a sound file holds, its version included, and in which words others are refused.
"""

import contextlib
import json
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

from chitragupta.core import _file_lock
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.refusals import Conflict

LATER = "{path} was written by a later version of chitragupta. Update chitragupta to read it."


def read(
    path: Path,
    version: int,
    sound: Callable[[Any], bool],
    *,
    damaged: Conflict,
    later: Conflict,
) -> Any:
    """`FileNotFoundError` is left to the caller. A later version is named before the rest is
    looked at, since its shape may have changed too.
    """
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except (OSError, ValueError, RecursionError) as exc:
        raise damaged from exc
    if isinstance(held, dict) and isinstance(held.get("v"), int) and held["v"] > version:
        raise later
    if not sound(held):
        raise damaged
    return held


def write(path: Path, held: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(path, json.dumps(held, indent=2, ensure_ascii=False) + "\n")


@contextlib.contextmanager
def locked(path: Path, busy: str) -> Iterator[None]:
    try:
        with _file_lock.held(path):
            yield
    except _file_lock.Busy:
        raise Conflict(busy) from None
