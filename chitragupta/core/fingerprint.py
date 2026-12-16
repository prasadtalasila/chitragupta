"""What a person saw of some files, as one hash: a write the webapp was
asked for runs only while the files still match it, and a page knows
whether text the core read is the text it holds. Standard library only."""

import hashlib
from collections.abc import Iterable, Mapping
from pathlib import Path

ABSENT = b"absent"


def fingerprint(paths: Iterable[Path], read: Mapping[Path, bytes] | None = None) -> str:
    """Over each path and its bytes, or its absence. `read`: bytes already
    read for a path, hashed instead of reading it again."""
    found = hashlib.sha256()
    for path in sorted({Path(path) for path in paths}):
        found.update(path.as_posix().encode("utf-8") + b"\0")
        # A directory reads as absent: Windows refuses to open one with PermissionError.
        if read is not None and path in read:
            data = read[path]
        elif path.is_file():
            data = path.read_bytes()
        else:
            found.update(ABSENT)
            continue
        found.update(str(len(data)).encode("ascii") + b"\0" + data)
    return found.hexdigest()
