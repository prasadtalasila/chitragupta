"""A webapp home's `auth.json`: a symbolic link to the person's, or a copy where a link cannot be
made, copied back when only the webapp's changed. A login the person deleted is never copied back:
the copy is removed. A copy whose base is missing decides nothing: the person's file is never
touched on a guess.
"""

import contextlib
import hashlib
import os
import secrets
import sys
import tempfile
from pathlib import Path

AUTH = "auth.json"
BASE = ".auth.json.sha256"

KEPT = (
    "chitragupta webapp: kept your {title} login: it changed in your {title} home and "
    "in the webapp's copy {path}, which was not copied back."
)
UNKNOWN = (
    "chitragupta webapp: left your {title} login alone: the webapp's copy {path} lost its record "
    "of where it came from, so nothing was copied to your {title} home {home}. Delete that copy "
    "if you logged out on purpose; otherwise log in again in {home}."
)


# `mkstemp` makes the file `0600` and new, never through a link; it is
# renamed over the target only once whole.
def replace(path: Path, data: bytes) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(descriptor, view) :]
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = -1
        os.replace(temporary, path)
    except BaseException:
        if descriptor >= 0:
            os.close(descriptor)
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise


def digest(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return ""


# None when missing; "" records that the person had no login when the copy was made.
def _base(directory: Path) -> str | None:
    return (directory / BASE).read_text(encoding="utf-8") if (directory / BASE).exists() else None


def _warned(message: str) -> str:
    sys.stderr.write(message + "\n")
    sys.stderr.flush()
    return message


def settle(directory: Path, person: Path, title: str) -> str | None:
    """Copies a changed copy of the login back, unless the person's changed too since it was copied
    in; then keeps the person's and warns.
    """
    copy, theirs = directory / AUTH, person / AUTH
    if copy.is_symlink() or not copy.exists():
        return None
    base = _base(directory)
    if base is None:
        same = digest(copy) == digest(theirs)
        return None if same else _warned(UNKNOWN.format(title=title, path=copy, home=person))
    # A recorded base means the person had a login: gone now, they deleted it.
    if base and not theirs.exists():
        copy.unlink()
        return None
    if digest(copy) == base:
        return None
    if digest(theirs) != base:
        return _warned(KEPT.format(title=title, path=copy))
    replace(theirs, copy.read_bytes())
    replace(directory / BASE, digest(theirs).encode("utf-8"))
    return None


def link(directory: Path, person: Path) -> None:
    target, theirs = directory / AUTH, person / AUTH
    had = _base(directory)
    # A deleted login and a first one look alike here: recording a base would decide between them.
    if had is None and not theirs.exists() and target.exists() and not target.is_symlink():
        return
    replace(directory / BASE, digest(theirs).encode("utf-8"))
    temporary = target.with_name(f"{AUTH}.{secrets.token_hex(8)}.link")
    try:
        os.symlink(theirs, temporary)
    except OSError:
        # A copy left after the person deleted their login would read as a new one and be copied
        # back. With no base they never had one: the copy is a login made here, not yet settled.
        if theirs.exists():
            replace(target, theirs.read_bytes())
        elif had:
            target.unlink(missing_ok=True)
        return
    try:
        os.replace(temporary, target)
    except OSError:
        temporary.unlink()
        raise
