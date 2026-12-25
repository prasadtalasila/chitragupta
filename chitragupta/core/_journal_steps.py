"""A redo journal's steps, its file listing, and the one placement that run and
recovery share. Imports nothing from `core/draft/`."""

import contextlib
import hashlib
import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core._file_lock import is_held
from chitragupta.core.refusals import Conflict, Refusal

ABSENT = "absent"
TXID = r"[0-9A-Za-z_-]+"
_JOURNAL = re.compile(rf"(?P<id>{TXID})\.(?:pending|committed)\.json")
_MALFORMED = (OSError, ValueError, KeyError, TypeError, AttributeError)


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
    done: bool


CHANGED = "changed after it was placed"


class _ChangedSincePlaced(Exception):
    pass


@dataclass
class _Placing:
    journal: Path
    recovering: bool
    overwritten: list[str] = field(default_factory=list)


TEMP_SUFFIX = ".jtmp"


def _write_file(path: Path, data: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def journal_dir() -> Path:
    return config.CONTENT_DIR / ".journal"


def _relative(path: Path) -> str:
    try:
        return Path(os.path.relpath(path, config.PROJECT_ROOT)).as_posix()
    except ValueError:  # another Windows drive
        return Path(os.path.abspath(path)).as_posix()


def _absolute(relative: str) -> Path:
    return config.PROJECT_ROOT / relative


def _temp(path: Path, txid: str) -> Path:
    return path.with_name(f".{path.name}.{txid}{TEMP_SUFFIX}")


def journal_debris(path: Path) -> bool:
    """The journal folder, a file in it, or a staged temp: never backed up
    or snapshotted, since a copy written back would look like a crash."""
    folder = journal_dir()
    named = path.name.startswith(".") and path.name.endswith(TEMP_SUFFIX)
    return named or path == folder or folder in path.parents


def _digest(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return ABSENT


def _sync_folder(folder: Path) -> None:
    if sys.platform != "win32":  # pragma: no cover-windows
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _not_written(what: str, error: OSError) -> NotWritten:
    return NotWritten(f"{what} failed before anything was written: {error}. Nothing was changed.")


def _body(journal: Path) -> dict:
    return json.loads(journal.read_text(encoding="utf-8"))


def _named(journal: Path) -> set[str]:
    try:
        return {str(step["path"]) for step in _body(journal)["steps"]}
    except _MALFORMED:
        return set()


def _journals() -> Iterator[tuple[str, Path]]:
    folder = journal_dir()
    if not folder.is_dir():
        return
    for journal in sorted(folder.iterdir()):
        found = _JOURNAL.fullmatch(journal.name)
        if found:
            yield found["id"], journal


def _holds(journal: Path, names: set[str], folders: tuple[str, ...]) -> bool:
    return any(name in names or name.startswith(folders) for name in _named(journal))


def paths_in_flight(paths: Iterable[Path], under: Iterable[Path] = ()) -> list[str]:
    """Read-only: the journals naming one of `paths`, or a path under one of `under`."""
    names = {_relative(path) for path in paths}
    folders = tuple(f"{_relative(folder)}/" for folder in under)
    return sorted({txid for txid, journal in _journals() if _holds(journal, names, folders)})


_FINISHER = "The next carry, Undo or rollback on the draft, or the next webapp start,"
_IN_FLIGHT = {
    "writing": "a carry, Undo or rollback ({}) is writing these files. Try again in a moment.",
    "committed": "an unfinished carry, Undo or rollback ({}) still has files to place here. "
    f"{_FINISHER} finishes it.",
    "pending": "an abandoned carry, Undo or rollback ({}) left temporary files here. "
    f"{_FINISHER} removes them.",
}


def _doing(txid: str, journal: Path) -> str:
    if is_held(journal_dir() / f"{txid}.lock"):
        return "writing"
    return "committed" if journal.name.endswith(".committed.json") else "pending"


def refuse_in_flight(what: str, paths: Iterable[Path]) -> None:
    """A write outside the journal refused while a journal names one of its files,
    so recovery never places a carry's remainder over it."""
    names = {_relative(path) for path in paths}
    found: dict[str, list[str]] = {}
    for txid, journal in _journals():
        if _holds(journal, names, ()):
            found.setdefault(_doing(txid, journal), []).append(_relative(journal))
    if found:
        said = " Also, ".join(
            text.format(", ".join(found[doing]))
            for doing, text in _IN_FLIGHT.items()
            if doing in found
        )
        raise Conflict(f"{what} was refused: {said} Nothing was written.")


def write_draft_file(what: str, path: Path, data: bytes | str) -> None:
    """Every write of a file a journal can name, outside the journal: refused while one names it,
    and whole or not at all."""
    refuse_in_flight(what, [path])
    write_atomically(path, data)


def read_held(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def unchanged(held: Mapping[Path, bytes | None]) -> None:
    """A file a person also edits, compared just before it is replaced: no lock can stop an editor,
    so this narrows the window to the compare and the replace."""
    for path, data in held.items():
        if read_held(path) != data:
            raise Conflict(
                f"{path} changed while this command ran, so nothing was written. "
                "Run the command again."
            )


def write_unchanged(what: str, path: Path, held: bytes | None, data: bytes | str) -> None:
    unchanged({path: held})
    write_draft_file(what, path, data)


def _inside(relative: str) -> Path:
    path = Path(os.path.normpath(_absolute(relative)))
    content = Path(os.path.normpath(config.CONTENT_DIR))
    if not path.is_relative_to(content) or path == content:
        raise OSError(f"{relative} is outside the content folder")
    return path


def _unlinked(relative: str) -> Path:
    path = _inside(relative)
    content = Path(os.path.normpath(config.CONTENT_DIR))
    folder = content
    for part in path.relative_to(content).parts[:-1]:
        folder = folder / part
        if folder.parent != content and folder.is_symlink():  # pragma: no cover-windows
            raise OSError(f"{_relative(folder)} is a symbolic link")
    return path


def _mark_done(entry: _Entry, journal: Path) -> None:
    body = _body(journal)
    for step in body["steps"]:
        if step["path"] == entry["path"]:
            step["done"] = True
    staged = _temp(journal, journal.name.split(".", 1)[0])
    _write_file(staged, json.dumps(body, indent=1).encode("utf-8"))
    os.replace(staged, journal)
    _sync_folder(journal.parent)
    entry["done"] = True


def _place_one(entry: _Entry, guard: Callable[[Path], None], placing: _Placing) -> None:
    path = _unlinked(entry["path"])
    guard(path)
    if entry["temp"]:
        temp = _absolute(entry["temp"])
        held = _digest(path)
        if temp.exists():
            os.replace(temp, path)
            if held not in (entry["replaces"], entry["sha256"]):
                placing.overwritten.append(entry["path"])
        elif held != entry["sha256"] and placing.recovering:
            raise _ChangedSincePlaced(CHANGED)
    elif entry["done"]:
        if path.exists() and placing.recovering:
            raise _ChangedSincePlaced(CHANGED)
    else:
        if path.exists():
            changed = _digest(path) != entry["replaces"]
            path.unlink()
            if changed:
                placing.overwritten.append(entry["path"])
        _mark_done(entry, placing.journal)


def place(
    entries: list[_Entry], guard: Callable[[Path], None], placing: _Placing
) -> list[tuple[_Entry, str]]:
    """Idempotent: a step already done is left alone, and a done delete is
    recorded as done so a file re-created since is never deleted. A step
    under a symlinked folder, or outside the content folder, is never placed."""
    failed: list[tuple[_Entry, str]] = []
    for entry in entries:
        try:
            _place_one(entry, guard, placing)
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            # After the commit the carry stands: whatever fails is reported, never raised.
            failed.append((entry, str(exc)))
    return failed


def _placed(
    entries: list[_Entry], guard: Callable[[Path], None], journal: Path, recovering: bool
) -> Outcome:
    """Recovery also names a step placed and changed since, as `CHANGED`."""
    placing = _Placing(journal, recovering)
    failed = place(entries, guard, placing)
    failed = place([entry for entry, _ in failed], guard, placing)
    unplaced = [Unplaced(path=entry["path"], reason=reason) for entry, reason in failed]
    return Outcome(overwritten=placing.overwritten, unplaced=unplaced)


def _finish(entries: list[_Entry], committed: Path, outcome: Outcome) -> None:
    if any(left["reason"] != CHANGED for left in outcome.unplaced):
        return
    with contextlib.suppress(OSError):
        for folder in sorted({_absolute(entry["path"]).parent for entry in entries}):
            _sync_folder(folder)
        committed.unlink()
