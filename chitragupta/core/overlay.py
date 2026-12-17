"""Files as a planned write would leave them, for a read-only check.

A reader that calls `read` and `is_file` sees `texts` in place of the disk
while `over` is open, in this thread's context only; nothing is written.
"""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

_TEXTS: ContextVar[Mapping[Path, str]] = ContextVar("overlay", default={})


@contextmanager
def over(texts: Mapping[Path, str]) -> Iterator[None]:
    token = _TEXTS.set({path.resolve(): text for path, text in texts.items()})
    try:
        yield
    finally:
        _TEXTS.reset(token)


def read(path: Path) -> str:
    held = _TEXTS.get().get(path.resolve())
    return path.read_text(encoding="utf-8") if held is None else held


def is_file(path: Path) -> bool:
    return path.resolve() in _TEXTS.get() or path.is_file()
