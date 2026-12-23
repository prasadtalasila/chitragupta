"""Write a file whole or not at all: a temp sibling, then `os.replace`.

A torn parse would read as a finished one and never be re-parsed. Temp names are unique per call, so
pool workers never collide, and are removed on any failure, an interrupt too. The `OSError` reaches
the caller.
"""

import os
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
