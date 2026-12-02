import hashlib
import stat
from pathlib import Path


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


def tree_state(root: Path, *, exclude=()) -> dict[str, tuple]:
    excluded = {Path(item).as_posix() for item in exclude}
    found = {".": _entry(root)}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if not _excluded(relative, excluded):
            found[relative] = _entry(path)
    return found
