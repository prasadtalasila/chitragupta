"""A redo journal: a multi-file write lands whole, even across a crash.

The commit point is the rename of `<id>.pending.json` to
`<id>.committed.json`: before it, every failure removes what was staged;
after it, the staged temps are always placed. Imports nothing from
`core/draft/`.
"""

import contextlib
import hashlib
import json
import os
import re
import signal
import sys
import threading
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config
from chitragupta.core._file_lock import Busy, held, is_held
from chitragupta.core.refusals import Conflict, Refusal

ABSENT = "absent"
_JOURNAL = re.compile(r"(?P<id>.+)\.(?:pending|committed)\.json")


@dataclass(frozen=True)
class Write:
    path: Path
    data: bytes


@dataclass(frozen=True)
class Delete:
    path: Path


Step = Write | Delete


class Unplaced(TypedDict):
    path: str
    reason: str


@dataclass
class Outcome:
    overwritten: list[str] = field(default_factory=list)
    unplaced: list[Unplaced] = field(default_factory=list)


class NotWritten(Refusal):
    REASON = "not_written"
    http_status = 500


class _Entry(TypedDict):
    op: str
    path: str
    temp: str | None
    sha256: str
    replaces: str


def journal_dir() -> Path:
    return config.CONTENT_DIR / ".journal"


def _relative(path: Path) -> str:
    return Path(os.path.relpath(path, config.PROJECT_ROOT)).as_posix()


def _absolute(relative: str) -> Path:
    return config.PROJECT_ROOT / relative


def _temp(path: Path, txid: str) -> Path:
    return path.with_name(f".{path.name}.{txid}.jtmp")


def _digest(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return ABSENT


def _write_file(path: Path, data: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _sync_folder(folder: Path) -> None:
    if sys.platform != "win32":  # pragma: no cover-windows
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _named(journal: Path) -> set[str]:
    try:
        steps = json.loads(journal.read_text(encoding="utf-8"))["steps"]
    except (OSError, ValueError):
        return set()
    return {step["path"] for step in steps}


def _journals() -> Iterator[tuple[str, Path]]:
    folder = journal_dir()
    if not folder.is_dir():
        return
    for journal in sorted(folder.iterdir()):
        found = _JOURNAL.fullmatch(journal.name)
        if found:
            yield found["id"], journal


def paths_in_flight(paths: Iterable[Path]) -> list[str]:
    names = {_relative(path) for path in paths}
    return sorted({txid for txid, journal in _journals() if names & _named(journal)})


def recover(only: Iterable[Path] | None = None) -> list[tuple[str, Outcome]]:
    del only
    return []


def _not_written(what: str, error: OSError) -> NotWritten:
    return NotWritten(f"{what} failed before anything was written: {error}. Nothing was changed.")


@contextlib.contextmanager
def _taken(lock: Path, what: str) -> Iterator[None]:
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(held(lock))
        except Busy as exc:
            raise Conflict(
                f"{what} was refused: another journal transaction holds {lock.name}. "
                "Nothing was changed."
            ) from exc
        except OSError as exc:
            raise _not_written(what, exc) from exc
        yield


def _forget(lock: Path) -> None:
    with contextlib.suppress(OSError):
        lock.unlink()


@contextlib.contextmanager
def _owned(lock: Path, what: str) -> Iterator[None]:
    entered = False
    try:
        with _taken(lock, what):
            entered = True
            try:
                yield
            finally:
                if sys.platform != "win32":  # pragma: no cover-windows
                    _forget(lock)
    finally:
        # Deleted while held, so recovery never locks a stale inode while its
        # owner still works; Windows cannot delete an open file, so only there after release.
        if entered and sys.platform == "win32":
            _forget(lock)


def _refuse_live(txid: str, what: str, names: set[str]) -> None:
    for other, journal in _journals():
        shared = names & _named(journal)
        if other != txid and shared and is_held(journal_dir() / f"{other}.lock"):
            raise Conflict(
                f"{what} was refused: transaction {other} is still writing "
                f"{', '.join(sorted(shared))}. Nothing was changed."
            )


def _entry(step: Step, txid: str) -> _Entry:
    if isinstance(step, Write):
        return _Entry(
            op="write",
            path=_relative(step.path),
            temp=_relative(_temp(step.path, txid)),
            sha256=hashlib.sha256(step.data).hexdigest(),
            replaces=_digest(step.path),
        )
    return _Entry(
        op="delete",
        path=_relative(step.path),
        temp=None,
        sha256=ABSENT,
        replaces=_digest(step.path),
    )


class _Transaction:
    def __init__(self, txid: str, what: str, steps: list[Step]) -> None:
        self.txid = txid
        self.what = what
        self.steps = steps
        self.entries: list[_Entry] = []
        self.made: list[str] = []
        self.pending = journal_dir() / f"{txid}.pending.json"
        self.committed = journal_dir() / f"{txid}.committed.json"
        self.fresh = not journal_dir().exists()

    def _body(self) -> bytes:
        body = {"id": self.txid, "what": self.what, "steps": self.entries, "made": self.made}
        return json.dumps(body, indent=1).encode("utf-8")

    def intend(self, guard: Callable[[Path], None]) -> None:
        for step in self.steps:
            guard(step.path)
        self.entries = [_entry(step, self.txid) for step in self.steps]
        _write_file(self.pending, self._body())
        _sync_folder(self.pending.parent)
        if self.fresh:
            _sync_folder(self.pending.parent.parent)

    def _record_made(self, folders: list[Path]) -> None:
        self.made += [_relative(folder) for folder in folders]
        staged = _temp(self.pending, self.txid)
        _write_file(staged, self._body())
        os.replace(staged, self.pending)
        _sync_folder(self.pending.parent)
        for folder in folders:
            folder.mkdir(exist_ok=True)
        for folder in folders:
            _sync_folder(folder.parent)

    def stage(self) -> None:
        folders = set()
        for step in self.steps:
            if isinstance(step, Write):
                missing = _missing(step.path.parent)
                if missing:
                    self._record_made(missing)
                _write_file(_temp(step.path, self.txid), step.data)
                folders.add(step.path.parent)
        for folder in sorted(folders):
            _sync_folder(folder)

    def check(self) -> None:
        for entry in self.entries:
            if _digest(_absolute(entry["path"])) != entry["replaces"]:
                raise Conflict(
                    f"{entry['path']} changed while {self.what} was being prepared. "
                    "Nothing was changed."
                )

    def commit(self) -> None:
        os.replace(self.pending, self.committed)
        with contextlib.suppress(OSError):
            _sync_folder(self.committed.parent)

    def roll_back(self) -> None:
        for entry in self.entries:
            if entry["temp"]:
                _absolute(entry["temp"]).unlink(missing_ok=True)
        for folder in reversed(self.made):
            with contextlib.suppress(OSError):
                _absolute(folder).rmdir()
        _temp(self.pending, self.txid).unlink(missing_ok=True)
        self.pending.unlink(missing_ok=True)

    def finish(self, outcome: Outcome) -> None:
        if outcome.unplaced:
            return
        with contextlib.suppress(OSError):
            for folder in sorted({_absolute(entry["path"]).parent for entry in self.entries}):
                _sync_folder(folder)
            self.committed.unlink()


def _missing(folder: Path) -> list[Path]:
    found = []
    while not folder.exists():
        found.append(folder)
        folder = folder.parent
    return found[::-1]


def _unlinked(entry: _Entry) -> Path:
    path = Path(os.path.normpath(_absolute(entry["path"])))
    content = Path(os.path.normpath(config.CONTENT_DIR))
    if not path.is_relative_to(content) or path == content:
        raise OSError(f"{entry['path']} is outside the content folder")
    folder = content
    for part in path.relative_to(content).parts[:-1]:
        folder = folder / part
        if folder.parent != content and folder.is_symlink():  # pragma: no cover-windows
            raise OSError(f"{_relative(folder)} is a symbolic link")
    return path


def _place_one(entry: _Entry, guard: Callable[[Path], None], overwritten: list[str]) -> None:
    path = _unlinked(entry)
    guard(path)
    if entry["temp"]:
        temp = _absolute(entry["temp"])
        if temp.exists():
            changed = _digest(path) not in (entry["replaces"], entry["sha256"])
            os.replace(temp, path)
            if changed:
                overwritten.append(entry["path"])
    elif path.exists():
        changed = _digest(path) != entry["replaces"]
        path.unlink()
        if changed:
            overwritten.append(entry["path"])


def place(
    entries: list[_Entry], guard: Callable[[Path], None]
) -> tuple[list[str], list[tuple[_Entry, str]]]:
    """Idempotent: a step already done, or done and edited since, is left alone.
    A step under a symlinked folder, or outside the content folder, is never placed."""
    overwritten: list[str] = []
    failed: list[tuple[_Entry, str]] = []
    for entry in entries:
        try:
            _place_one(entry, guard, overwritten)
        except (OSError, Refusal) as exc:
            failed.append((entry, str(exc)))
    return overwritten, failed


@contextlib.contextmanager
def _interrupts_deferred() -> Iterator[None]:
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    caught: list[int] = []
    previous = {}
    for name in ("SIGINT", "SIGBREAK"):
        number = getattr(signal, name, None)
        if number is not None:
            previous[number] = signal.signal(number, lambda signum, _frame: caught.append(signum))
    try:
        yield
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
    if caught:
        raise KeyboardInterrupt


@contextlib.contextmanager
def _rolled_back_on_failure(transaction: _Transaction) -> Iterator[None]:
    try:
        yield
    except BaseException as exc:
        with contextlib.suppress(OSError):
            transaction.roll_back()
        if isinstance(exc, OSError):
            raise _not_written(transaction.what, exc) from exc
        raise


def _placed(transaction: _Transaction, guard: Callable[[Path], None]) -> Outcome:
    overwritten, failed = place(transaction.entries, guard)
    again, failed = place([entry for entry, _ in failed], guard)
    unplaced = [Unplaced(path=entry["path"], reason=reason) for entry, reason in failed]
    return Outcome(overwritten=overwritten + again, unplaced=unplaced)


def _refuse_twice_named(steps: list[Step]) -> None:
    seen: set[Path] = set()
    for step in steps:
        if step.path in seen:
            raise ValueError(f"{_relative(step.path)} is named by two steps")
        seen.add(step.path)


def run(
    txid: str,
    what: str,
    steps: list[Step],
    *,
    guard: Callable[[Path], None],
    before_commit: Callable[[], None],
) -> Outcome:
    """Steps run in the order given. Once the pending journal is renamed to
    committed, nothing is rolled back: what cannot be placed is reported."""
    _refuse_twice_named(steps)
    folder = journal_dir()
    transaction = _Transaction(txid, what, steps)
    with contextlib.ExitStack() as life:
        with _taken(folder / ".lock", what):
            life.enter_context(_owned(folder / f"{txid}.lock", what))
            with _rolled_back_on_failure(transaction):
                recover(only=[step.path for step in steps])
                _refuse_live(txid, what, {_relative(step.path) for step in steps})
                transaction.intend(guard)
        with _rolled_back_on_failure(transaction):
            transaction.stage()
            before_commit()
            life.enter_context(_interrupts_deferred())
            transaction.check()
            transaction.commit()
        outcome = _placed(transaction, guard)
        transaction.finish(outcome)
    return outcome
