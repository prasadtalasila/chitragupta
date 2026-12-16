"""The one core executor: every in-process core call runs on its single
thread, in arrival order. Never add a second, and never raise
`max_workers`: core reads assume one caller at a time. A slow verb runs in
a process of its own instead (`_spare.py`)."""

import asyncio
import hashlib
import logging
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

from fastapi import FastAPI, Request

from chitragupta.core import config, results
from chitragupta.core._journal import recover
from chitragupta.core._journal_steps import CHANGED
from chitragupta.core.refusals import Conflict

THREAD_NAME = "chitragupta-core"

CONFIG_CHANGED = (
    "config.toml changed after the webapp started. "
    "Restart `chitragupta webapp` to use the new settings."
)

SLOW = "`{name}` is a slow verb's builder: it runs in `_spare.py`'s lane, never here."

T = TypeVar("T")

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Stamp:
    size: int
    mtime_ns: int
    digest: str


def _digest(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def stamp(path: Path) -> Stamp | None:
    try:
        info = path.stat()
    except OSError:
        return None
    digest = _digest(path)
    return None if digest is None else Stamp(info.st_size, info.st_mtime_ns, digest)


# The core read config.toml once, at import; the CLI reads it on every run.
# A changed file would make the two answer differently, so a call refuses.
# The digest keeps a rewrite of the same bytes from counting as a change, and
# the stamp then takes the new stat, so later calls need not hash again.
def recheck(taken: Stamp | None, path: Path) -> tuple[bool, Stamp | None]:
    try:
        info = path.stat()
    except OSError:
        return taken is not None, taken
    if taken is None:
        return _digest(path) is not None, None
    if (info.st_size, info.st_mtime_ns) == (taken.size, taken.mtime_ns):
        return False, taken
    if _digest(path) != taken.digest:
        return True, taken
    return False, Stamp(info.st_size, info.st_mtime_ns, taken.digest)


class Core(ThreadPoolExecutor):
    def __init__(self) -> None:
        super().__init__(max_workers=1, thread_name_prefix=THREAD_NAME)
        self.config_path = config.CONFIG_PATH
        self.config_stamp = stamp(self.config_path)


def new() -> Core:
    return Core()


def finish_journals() -> None:
    """Start-up never fails on the journal: a read-only content folder is logged."""
    try:
        found = recover()
    except (OSError, ValueError) as exc:
        log.warning("The redo journal could not be recovered at start-up: %s", exc)
        return
    for txid, outcome in found:
        if outcome.overwritten:
            log.warning(
                "Carry or Undo %s was finished at start-up over an edit made since to %s.",
                txid,
                ", ".join(outcome.overwritten),
            )
        changed = [left["path"] for left in outcome.unplaced if left["reason"] == CHANGED]
        if changed:
            log.warning(
                "Carry or Undo %s was finished at start-up, leaving alone %s: changed after "
                "it was placed.",
                txid,
                ", ".join(changed),
            )
        unplaced = [left for left in outcome.unplaced if left["reason"] != CHANGED]
        if unplaced:
            log.warning(
                "Carry or Undo %s still has files to place: %s. The next carry or Undo on "
                "these drafts, or the next webapp start, places them.",
                txid,
                ", ".join(f"{left['path']} ({left['reason']})" for left in unplaced),
            )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Before any request, so nothing else runs: not on the core thread, which a
    # restarted lifespan has shut down, and not refused for a changed config.toml.
    finish_journals()
    app.state.spares.prime()
    try:
        yield
    finally:
        app.state.spares.close()
        app.state.core.shutdown(wait=False, cancel_futures=True)


def refuse_if_moved(core: Core) -> None:
    moved, core.config_stamp = recheck(core.config_stamp, core.config_path)
    if moved:
        raise Conflict(CONFIG_CHANGED)


def begin(core: Core, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> "asyncio.Future[T]":
    """The call's own future, unshielded: it ends when the call does,
    whether or not its caller is still waiting. A slow verb's builder never
    runs here (#1420): it would hold every other call behind it."""
    if results.slow(fn):
        raise ValueError(SLOW.format(name=fn.__qualname__))
    refuse_if_moved(core)
    return asyncio.wrap_future(core.submit(fn, *args, **kwargs))


async def submit(core: Core, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    # Shielded: a caller that leaves gets the call finished and its result dropped.
    return await asyncio.shield(begin(core, fn, *args, **kwargs))


async def call(request: Request, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    return await submit(request.app.state.core, fn, *args, **kwargs)
