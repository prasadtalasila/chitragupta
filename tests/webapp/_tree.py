import hashlib
import os
import stat
from pathlib import Path

PAST = 1_600_000_000


def _entry(path: Path) -> tuple:
    info = path.lstat()
    if stat.S_ISDIR(info.st_mode):
        kind, digest = "dir", None
    elif stat.S_ISREG(info.st_mode):
        kind, digest = "file", hashlib.sha256(path.read_bytes()).hexdigest()
    else:
        kind, digest = "other", None
    return (kind, info.st_size, info.st_mtime_ns, info.st_mode, digest)


def _excluded(relative: str, exclude: set[str]) -> bool:
    return any(relative == item or relative.startswith(item + "/") for item in exclude)


def _without_mtime(entry: tuple) -> tuple:
    kind, size, _, mode, digest = entry
    return (kind, size, None, mode, digest)


def tree_state(root: Path, *, exclude=(), parent_mtime_of=()) -> dict[str, tuple]:
    excluded = {Path(item).as_posix() for item in exclude}
    parents = {Path(item).parent.as_posix() for item in parent_mtime_of}
    found = {".": _entry(root)}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if not _excluded(relative, excluded):
            found[relative] = _entry(path)
    return {
        relative: _without_mtime(entry) if relative in parents else entry
        for relative, entry in found.items()
    }


def freeze(root: Path) -> None:
    for path in sorted(root.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        os.utime(path, (PAST, PAST))
    os.utime(root, (PAST, PAST))
