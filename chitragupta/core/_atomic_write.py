"""Write a file whole or not at all: a temp sibling, then `os.replace`.

A torn parse would read as a finished one and never be re-parsed. Temp names are unique per call, so
pool workers never collide, and are removed on any failure, an interrupt too. The `OSError` reaches
the caller.
"""

import contextlib
import os
import stat
import uuid
from pathlib import Path


def temp_sibling(path: Path) -> Path:
    return path.with_name(f"{path.name}.tmp-{os.getpid()}-{uuid.uuid4().hex}")


def write_atomically(path: Path, data: bytes | str) -> None:
    """Text is UTF-8, never the locale codec (cp1252 on Windows)."""
    tmp = temp_sibling(path)
    try:
        if isinstance(data, bytes):
            tmp.write_bytes(data)
        else:
            tmp.write_text(data, encoding="utf-8")
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def write_over(path: Path, data: bytes | str) -> None:
    """`write_atomically`, but a link stays a link and an existing file keeps its mode."""
    target = path.resolve()
    mode = stat.S_IMODE(target.stat().st_mode) if target.is_file() else None
    write_atomically(target, data)
    if mode is not None:
        target.chmod(mode)


def write_authored(path: Path, data: bytes | str) -> None:
    """`write_over` for a file its author may have made read-only on purpose: replacing it asks only
    the folder, so the file is opened for writing first and refuses as a plain write would.
    """
    with contextlib.suppress(FileNotFoundError):
        path.open("r+b").close()
    write_over(path, data)
