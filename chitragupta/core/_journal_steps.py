"""A redo journal's steps, its file listing, and the one placement that run and
recovery share. Imports nothing from `core/draft/`."""

import contextlib
import hashlib
import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config
from chitragupta.core.refusals import Refusal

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


TEMP_SUFFIX = ".jtmp"


def journal_dir() -> Path:
    return config.CONTENT_DIR / ".journal"


def _relative(path: Path) -> str:
    return Path(os.path.relpath(path, config.PROJECT_ROOT)).as_posix()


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


def _place_one(entry: _Entry, guard: Callable[[Path], None], overwritten: list[str]) -> None:
    path = _unlinked(entry["path"])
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
        except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            # After the commit the carry stands: whatever fails is reported, never raised.
            failed.append((entry, str(exc)))
    return overwritten, failed


def _placed(entries: list[_Entry], guard: Callable[[Path], None]) -> Outcome:
    overwritten, failed = place(entries, guard)
    again, failed = place([entry for entry, _ in failed], guard)
    unplaced = [Unplaced(path=entry["path"], reason=reason) for entry, reason in failed]
    return Outcome(overwritten=overwritten + again, unplaced=unplaced)


def _finish(entries: list[_Entry], committed: Path, outcome: Outcome) -> None:
    if outcome.unplaced:
        return
    with contextlib.suppress(OSError):
        for folder in sorted({_absolute(entry["path"]).parent for entry in entries}):
            _sync_folder(folder)
        committed.unlink()
