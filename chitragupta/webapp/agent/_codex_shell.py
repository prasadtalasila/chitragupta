"""A Codex command request into the `Action` `decide` judges: the line
unwrapped from Codex's login shell, and a working directory other than
the root named with `cd`. Pure, but for finding the host's shells."""

import os
import shlex
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path

from chitragupta.core.policy.actions import Action, Command, Network, Tool

SHELLS = frozenset({"sh", "bash", "zsh"})
# Codex's wrapper on Windows is not measured: there no line is unwrapped.
WINDOWS = sys.platform == "win32"


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def shells() -> frozenset[str]:
    """The literal paths a wrapper's shell may have: the account's login
    shell, which Codex wraps in (CX2), and `sh`, `bash` and `zsh` on `PATH`
    or in `/bin` and `/usr/bin`, each kept only when root owns all of it."""
    return frozenset() if WINDOWS else _posix_shells()


def _posix_shells() -> frozenset[str]:  # pragma: no cover-windows
    import pwd

    found = [pwd.getpwuid(os.getuid()).pw_shell, *(shutil.which(name) for name in SHELLS)]
    found += [f"{folder}/{name}" for folder in ("/bin", "/usr/bin") for name in SHELLS]
    return frozenset(path for path in found if path and _canonical(path) and _root_owned(path))


def _canonical(path: str) -> bool:
    return os.path.isabs(path) and os.path.normpath(path) == path


# A shell the agent could replace or re-point (a link it made, a file in a
# folder it can write) would let a line it chose run unjudged: every part
# of the path and of its real path must be root's and not group or other
# writable, a symbolic link only root's.
def _root_owned(path: str) -> bool:  # pragma: no cover-windows
    import stat

    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return False
        for whole in (path, os.path.realpath(path)):
            parts = whole.split(os.sep)
            for at in range(1, len(parts) + 1):
                found = os.lstat(os.sep.join(parts[:at]) or os.sep)
                linked = stat.S_ISLNK(found.st_mode)
                if found.st_uid != 0 or (not linked and found.st_mode & 0o022):
                    return False
    except OSError:
        return False
    return True


# Matched literally, never resolved: `/tmp/x/bash` linked to `/bin/bash`, or
# `/bin/../bin/bash`, is judged whole, so nothing the agent made is trusted.
def trusted(program: str) -> bool:
    return os.path.basename(program) in SHELLS and _canonical(program) and program in shells()


def unwrap(command: str) -> str:
    """The line inside Codex's login-shell wrapper; anything else whole."""
    try:
        words = shlex.split(command)
    except ValueError:
        return command
    if len(words) == 3 and words[1] in ("-lc", "-c") and trusted(words[0]):
        return words[2]
    return command


def action(params: Mapping, root: Path) -> Action:
    if params.get("networkApprovalContext"):
        return Network("shell")
    if params.get("kind") == "writeStdin":
        return Tool("write_stdin")
    line = unwrap(_text(params.get("command")))
    cwd = _text(params.get("cwd"))
    if cwd and Path(cwd) != root:
        return Command(f"cd {shlex.quote(cwd)} && {line}")
    return Command(line)
