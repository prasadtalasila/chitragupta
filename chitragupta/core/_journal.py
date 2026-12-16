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
import threading
from collections.abc import Callable, Iterator
from pathlib import Path

from chitragupta.core._file_lock import is_held
from chitragupta.core._journal_recovery import _owned, _recovered, _taken, recover
from chitragupta.core._journal_steps import (
    ABSENT,
    TXID,
    Delete,
    NotWritten,
    Outcome,
    Step,
    Unplaced,
    Write,
    _absolute,
    _digest,
    _Entry,
    _finish,
    _journals,
    _named,
    _not_written,
    _placed,
    _relative,
    _sync_folder,
    _temp,
    _unlinked,
    journal_dir,
    paths_in_flight,
)
from chitragupta.core.refusals import Conflict

__all__ = [
    "ABSENT",
    "Delete",
    "NotWritten",
    "Outcome",
    "Step",
    "Unplaced",
    "Write",
    "journal_dir",
    "paths_in_flight",
    "recover",
    "run",
]


def _write_file(path: Path, data: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _refuse_live(txid: str, what: str, names: set[str]) -> None:
    for other, journal in _journals():
        shared = ", ".join(sorted(names & _named(journal)))
        if other == txid or not shared:
            continue
        if is_held(journal_dir() / f"{other}.lock"):
            raise Conflict(
                f"{what} was refused: transaction {other} is still writing {shared}. "
                "Nothing was changed."
            )
        raise Conflict(
            f"{what} was refused: transaction {other} is unfinished on {shared} and "
            "recovery could not finish it. Check those files, then remove "
            f"{_relative(journal)} to go on. Nothing was changed."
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
            _unlinked(_relative(step.path))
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

    def commit(self) -> Outcome | None:
        """None once the commit is on disk; otherwise every step unplaced,
        since a placement could outlive a commit the disk never kept."""
        os.replace(self.pending, self.committed)
        try:
            _sync_folder(self.committed.parent)
        except OSError as exc:
            reason = (
                f"the committed journal could not be synced to disk ({exc}); recovery places it"
            )
            return Outcome(
                unplaced=[Unplaced(path=entry["path"], reason=reason) for entry in self.entries]
            )
        return None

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
        _finish(self.entries, self.committed, outcome)


def _missing(folder: Path) -> list[Path]:
    found = []
    while not folder.exists():
        found.append(folder)
        folder = folder.parent
    return found[::-1]


@contextlib.contextmanager
def _interrupts_deferred() -> Iterator[list[int]]:
    # Caught before the commit, an interrupt is raised there; caught after, it is dropped.
    caught: list[int] = []
    if threading.current_thread() is not threading.main_thread():
        yield caught
        return
    previous = {}
    for name in ("SIGINT", "SIGBREAK"):
        number = getattr(signal, name, None)
        if number is not None:
            previous[number] = signal.signal(number, lambda signum, _frame: caught.append(signum))
    try:
        yield caught
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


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


def _refuse_bad_id(txid: str) -> None:
    if not re.fullmatch(TXID, txid):
        raise ValueError(f"{txid!r} is not a transaction id: use letters, digits, - and _")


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
    _refuse_bad_id(txid)
    _refuse_twice_named(steps)
    folder = journal_dir()
    transaction = _Transaction(txid, what, steps)
    with contextlib.ExitStack() as life:
        with _taken(folder / ".lock", what):
            life.enter_context(_owned(folder / f"{txid}.lock", what))
            with _rolled_back_on_failure(transaction):
                _recovered({_relative(step.path) for step in steps})
                _refuse_live(txid, what, {_relative(step.path) for step in steps})
                transaction.intend(guard)
        with _rolled_back_on_failure(transaction):
            transaction.stage()
            before_commit()
            caught = life.enter_context(_interrupts_deferred())
            transaction.check()
            if caught:
                raise KeyboardInterrupt
            unsynced = transaction.commit()
        outcome = unsynced or _placed(transaction.entries, guard)
        transaction.finish(outcome)
    return outcome
