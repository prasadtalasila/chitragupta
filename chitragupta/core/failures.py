"""What the user's machine or files did wrong, as a refusal naming the file and the fix. Only
failures recognised by type and code are translated: anything else is a bug and keeps its traceback.
"""

import errno
import os
import re
from pathlib import Path
from types import TracebackType

from chitragupta.core.refusals import EnvironmentRefused, Refusal

_AGAIN = "then run this again."
# `{path}` is the file the system call named.
_BY_ERRNO = {
    errno.EACCES: (
        "Permission denied: {path}.",
        f"Check that you may read and write it and the folder it is in, {_AGAIN}",
    ),
    errno.EROFS: (
        "{path} is on a read-only file system.",
        f"Make it writable, or move the project, {_AGAIN}",
    ),
    errno.ENOSPC: ("The disk is full: {path} could not be written.", f"Free some space, {_AGAIN}"),
    errno.EISDIR: (
        "{path} is a folder, but a file is needed there.",
        f"Move the folder aside, {_AGAIN}",
    ),
    errno.ENOTDIR: (
        "{path} cannot be used: a folder is needed, but there is a file in its place.",
        f"Move the file aside, {_AGAIN}",
    ),
    errno.EEXIST: (
        "{path} cannot be created: something else already has that name.",
        f"Move it aside, {_AGAIN}",
    ),
}
_BY_ERRNO[errno.EPERM] = _BY_ERRNO[errno.EACCES]

# `_atomic_write.temp_sibling`'s ending: the user knows the file, not its temporary copy.
_TEMP = re.compile(r"\.tmp-\d+-[0-9a-f]{32}$")


def decoded(raw: bytes, path: Path | None = None) -> str:
    """For bytes a caller must keep as they are: `_file_read` finds `path` here."""
    return raw.decode("utf-8")


def as_read_text(raw: bytes, path: Path | None = None) -> str:
    """As `Path.read_text(encoding="utf-8")` returns it, so the fingerprint matches `dossier
    stamp`'s. From the bytes already read, so copy and fingerprint agree even if the draft is saved
    in between.
    """
    return decoded(raw, path).replace("\r\n", "\n").replace("\r", "\n")


def explained(exc: BaseException) -> Refusal | None:
    if isinstance(exc, UnicodeDecodeError):
        return EnvironmentRefused(_not_utf8(exc))
    if isinstance(exc, OSError) and exc.filename is not None and exc.errno in _BY_ERRNO:
        cause, fix = _BY_ERRNO[exc.errno]
        path = _TEMP.sub("", os.fsdecode(exc.filename))
        return EnvironmentRefused(f"{cause.format(path=path)}\n{fix}")
    return None


def _not_utf8(exc: UnicodeDecodeError) -> str:
    path = _file_read(exc.__traceback__)
    name = "A file this command reads" if path is None else str(path)
    return (
        f"{name} is not UTF-8 text (byte 0x{exc.object[exc.start]:02x} at position {exc.start}).\n"
        f"Save it as UTF-8, or restore it if it is damaged, {_AGAIN}"
    )


def _file_read(trace: TracebackType | None) -> Path | None:
    # A decode error does not name its file; the innermost `Path.read_text` or `decoded` on the
    # stack does.
    found = None
    while trace is not None:
        frame = trace.tb_frame
        reader = frame.f_locals.get("self")
        if frame.f_code.co_name == "read_text" and isinstance(reader, Path):
            found = reader
        elif frame.f_code is decoded.__code__:
            found = frame.f_locals["path"]
        trace = trace.tb_next
    return found
