"""A redo journal's locks, and recovery of a journal whose owner is gone:
a committed one is placed, a pending one is removed with what it staged."""

import contextlib
import os
import re
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core._file_lock import Busy, held
from chitragupta.core._journal_steps import (
    _MALFORMED,
    CHANGED,
    TXID,
    NotWritten,
    Outcome,
    Unplaced,
    _absolute,
    _body,
    _Entry,
    _finish,
    _inside,
    _journals,
    _named,
    _not_written,
    _placed,
    _relative,
    _temp,
    _unlinked,
    journal_dir,
)
from chitragupta.core.refusals import Conflict, Refusal

_LOCK = re.compile(rf"(?P<id>{TXID})\.lock")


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


def _no_guard(_path: Path) -> None:
    pass


def _entries(txid: str, journal: Path) -> list[_Entry] | None:
    try:
        steps = _body(journal)["steps"]
        return [_recorded(txid, step) for step in steps]
    except FileNotFoundError:
        raise
    except _MALFORMED:
        return None


def _recorded(txid: str, step: dict) -> _Entry:
    path = str(step["path"])
    if step["op"] not in ("write", "delete"):
        raise ValueError(f"unknown step {step['op']}")
    temp = _relative(_temp(_absolute(path), txid)) if step["op"] == "write" else None
    return _Entry(
        op=step["op"],
        path=path,
        temp=temp,
        sha256=str(step["sha256"]),
        replaces=str(step["replaces"]),
        done=step.get("done") is True,
    )


def _rolled_forward(txid: str, journal: Path) -> Outcome:
    entries = _entries(txid, journal)
    if entries is None:
        return Outcome(unplaced=[Unplaced(path=_relative(journal), reason="unreadable")])
    outcome = _placed(entries, _no_guard, journal, True)
    _finish(entries, journal, outcome)
    return outcome


def _temps_named(txid: str) -> list[Path]:
    suffix = f".{txid}.jtmp"
    tops = [config.CONTENT_DIR, *filter(Path.is_symlink, config.CONTENT_DIR.iterdir())]
    return [
        Path(root) / name
        for top in tops
        for root, _folders, names in os.walk(top)
        for name in names
        if name.startswith(".") and name.endswith(suffix)
    ]


def _staged_by(txid: str, journal: Path) -> tuple[list[Path], list[str]]:
    try:
        body = _body(journal)
        paths = [str(step["path"]) for step in body["steps"]]
        made = [str(folder) for folder in body.get("made", [])]
    except FileNotFoundError:
        raise
    except _MALFORMED:
        return _temps_named(txid), []
    temps = [_temp(_unlinked(path), txid) for path in paths]
    return [*temps, _temp(journal, txid)], made


def _rolled_back(txid: str, journal: Path) -> Outcome:
    temps, made = _staged_by(txid, journal)
    folders = [_inside(folder) for folder in reversed(made)]
    for temp in temps:
        temp.unlink(missing_ok=True)
    for folder in folders:
        with contextlib.suppress(OSError):
            folder.rmdir()
    journal.unlink()
    return Outcome()


def _settled(txid: str) -> Outcome | None:
    committed = journal_dir() / f"{txid}.committed.json"
    pending = journal_dir() / f"{txid}.pending.json"
    if committed.exists():
        return _rolled_forward(txid, committed)
    if pending.exists():
        return _rolled_back(txid, pending)
    return None


def _recover_one(txid: str, found: list[tuple[str, Outcome]]) -> None:
    # Pending or committed is decided only once the lock is ours: until then a
    # live owner may still rename the journal or finish it.
    with (
        contextlib.suppress(Conflict, NotWritten, OSError, ValueError),
        _owned(journal_dir() / f"{txid}.lock", "Recovery"),
    ):
        outcome = _settled(txid)
        if outcome is not None:
            found.append((txid, outcome))


def _drop_lone_locks() -> None:
    owners = {txid for txid, _ in _journals()}
    for lock in sorted(journal_dir().iterdir()):
        named = _LOCK.fullmatch(lock.name)
        if named and named["id"] not in owners:
            with contextlib.suppress(Conflict, NotWritten, OSError), _owned(lock, "Recovery"):
                pass


def _recovered(only: set[str] | None) -> list[tuple[str, Outcome]]:
    found: list[tuple[str, Outcome]] = []
    listed = [txid for txid, journal in _journals() if only is None or only & _named(journal)]
    for txid in dict.fromkeys(listed):
        _recover_one(txid, found)
    if only is None:
        _drop_lone_locks()
    return found


def recover(only: Iterable[Path] | None = None) -> list[tuple[str, Outcome]]:
    """Every abandoned journal, or only those naming one of `only`. A journal
    whose lock is held, or recovery already running elsewhere, is left alone."""
    if not journal_dir().is_dir():
        return []
    names = None if only is None else {_relative(path) for path in only}
    try:
        with held(journal_dir() / ".lock"):
            return _recovered(names)
    except Busy:
        return []


def findings(found: list[tuple[str, Outcome]], when: str = "") -> list[str]:
    """What no later run can say: a file still unplaced keeps its journal."""
    said = []
    for txid, outcome in found:
        named = f"Carry, Undo or rollback {txid}"
        if outcome.overwritten:
            files = ", ".join(outcome.overwritten)
            said.append(f"{named} was finished{when} over an edit made since to {files}.")
        changed = [left["path"] for left in outcome.unplaced if left["reason"] == CHANGED]
        if changed:
            files = ", ".join(changed)
            said.append(f"{named} was finished{when}, leaving alone {files}: {CHANGED}.")
    return said


@contextlib.contextmanager
def told(found: list[tuple[str, Outcome]]) -> Iterator[None]:
    """The findings as notes, or inside the refusal when the work is refused."""
    said = findings(found)
    try:
        yield
    except Refusal as exc:
        exc.args = (" ".join([str(exc), *said]),)
        said = []
        raise
    finally:
        for text in said:
            events.note(f"[warning] {text}")
