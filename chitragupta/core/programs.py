"""Where a program this package launches comes from: PATH's absolute entries, never cwd.

On Windows `CreateProcess` and `shutil.which` search the current directory first, and a relative or
empty PATH entry is cwd anywhere: a cloned project is exactly where a `python.exe` can be planted.
Imports no other `chitragupta` module, so `hook_launchers.py` can use it without a `config.toml`.
"""

import errno
import os
import shutil
import sys


def resolve_program(name: str, path: str | None = None) -> str | None:
    """`shutil.which` gets the joined path, not `path=`, so Windows' implicit `.` never enters the
    search. On Windows a bare name gets `.exe`, not PATHEXT's first match: a `.bat` runs through
    cmd.exe, which re-parses the arguments.
    """
    suffix = ".exe" if sys.platform == "win32" and not os.path.splitext(name)[1] else ""
    searched = os.environ.get("PATH", os.defpath) if path is None else path
    for directory in searched.split(os.pathsep):
        if os.path.isabs(directory):
            found = shutil.which(os.path.join(directory, name + suffix))
            if found:
                return found
    return None


def require_program(name: str) -> str:
    """Raises `FileNotFoundError` as a launch of a missing program does, so a caller's `except
    OSError` keeps its meaning.
    """
    found = resolve_program(name)
    if found is None:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), name)
    return found
