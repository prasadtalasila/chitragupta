"""A run's report files are written aside and moved into place only when it finishes, so a run that
is stopped or fails leaves the last report as it was.
"""

import contextlib
import functools
import inspect
import os
import shutil
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextvars import ContextVar
from pathlib import Path
from typing import Any, TypeVar

from chitragupta.core.policy import guard
from chitragupta.core.text_digest import file_digest

PREFIX = ".staging-"
# A folder older than this was left by a run that was killed.
ABANDONED = 24 * 60 * 60

F = TypeVar("F", bound=Callable[..., Any])


class _State:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.closed = False
        # An outermost run has moved its files: the call's answer must now reach its caller.
        self.filed = False
        self.folders: set[Path] = set()


class _Run:
    def __init__(self, draft: Path, outer: "_Run | None", named: bool) -> None:
        self.draft = draft.resolve()
        # Taken before the builder reads the draft, so a save during the run reads as newer.
        self.digest = file_digest(self.draft) if named and self.draft.is_file() else None
        self.outer = outer
        self.folders: dict[Path, Path] = {}


_STATE = _State()
_RUN: ContextVar[_Run | None] = ContextVar("chitragupta_filing", default=None)


@contextlib.contextmanager
def filing(draft: Path, named: bool = True) -> Iterator[None]:
    """A run inside another moves its own files when it ends. `named`: its report records the
    draft's digest, which one that files nothing must not print.
    """
    run = _Run(Path(draft), _RUN.get(), named)
    token = _RUN.set(run)
    try:
        yield
        _file(run)
    finally:
        _RUN.reset(token)
        for folder in run.folders.values():
            shutil.rmtree(folder, ignore_errors=True)
            _STATE.folders.discard(folder)


def files_a_report(build: F) -> F:
    write = inspect.signature(build).parameters.get("write")
    unasked = True if write is None else write.default

    @functools.wraps(build)
    def run(draft: Path, *args: Any, **kwargs: Any) -> Any:
        named = bool(kwargs.get("write", unasked)) and guard.files()
        with filing(Path(draft), named):
            return build(draft, *args, **kwargs)

    return run  # type: ignore[return-value]


def staged(path: Path) -> Path:
    """Where to write what belongs at `path`: `path` itself outside a run."""
    run = _RUN.get()
    if run is None:
        return path
    if path.parent not in run.folders:
        _clear_abandoned(path.parent)
        folder = path.parent / f"{PREFIX}{uuid.uuid4().hex}"
        folder.mkdir(parents=True)
        run.folders[path.parent] = folder
        _STATE.folders.add(folder)
    return run.folders[path.parent] / path.name


def digest_of(draft: Path) -> str | None:
    """The digest the run now reviewing `draft` started from; None outside one."""
    run, wanted = _RUN.get(), Path(draft).resolve()
    while run is not None and run.draft != wanted:
        run = run.outer
    return run.digest if run else None


def close() -> bool:
    """For a worker being stopped: nothing is filed from here on. False when it is too late, and
    the caller should let the call answer. Waits for moves under way.
    """
    with _STATE.lock:
        if _STATE.filed:
            return False
        _STATE.closed = True
        return True


def closed() -> bool:
    return _STATE.closed


def discard() -> None:
    """The staged files, once the programs writing them are stopped."""
    for folder in list(_STATE.folders):
        shutil.rmtree(folder, ignore_errors=True)


# The report first: a move that fails then leaves an older render, which reads as older, never a new
# render beside the old report. The run record last: a reader takes the later for the newer.
def _place(path: Path) -> int:
    if path.name.endswith(".run.json"):
        return 3
    return {".md": 0, ".json": 1}.get(path.suffix, 2)


def _file(run: _Run) -> None:
    with _STATE.lock:
        if _STATE.closed:
            return
        _STATE.filed = _STATE.filed or run.outer is None
        moves = [
            (source, target / source.relative_to(folder))
            for target, folder in run.folders.items()
            for source in folder.rglob("*")
            if source.is_file()
        ]
        for source, destination in sorted(moves, key=lambda move: _place(move[0])):
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, destination)


def _clear_abandoned(folder: Path) -> None:
    for child in folder.glob(f"{PREFIX}*"):
        with contextlib.suppress(OSError):
            if time.time() - child.stat().st_mtime > ABANDONED:
                shutil.rmtree(child)
