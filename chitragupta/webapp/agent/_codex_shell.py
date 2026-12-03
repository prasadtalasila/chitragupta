"""A Codex command request into the `Action` `decide` judges: the line
unwrapped from Codex's login shell, and a working directory other than
the root named with `cd`. Pure, but for finding the host's shells."""

import os
import shlex
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path

from chitragupta.core.policy.decide import Action, Command, Network, Tool

SHELLS = frozenset({"sh", "bash", "zsh"})
# Codex's wrapper on Windows is not measured: there no line is unwrapped.
WINDOWS = sys.platform == "win32"


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def shells() -> frozenset[str]:
    """The real paths a wrapper's shell may have: the account's login shell,
    which Codex wraps in (CX2), and `sh`, `bash` and `zsh` on `PATH`."""
    return frozenset() if WINDOWS else _posix_shells()


def _posix_shells() -> frozenset[str]:  # pragma: no cover-windows
    import pwd

    found = [pwd.getpwuid(os.getuid()).pw_shell, *(shutil.which(name) for name in sorted(SHELLS))]
    return frozenset(os.path.realpath(path) for path in found if path and os.path.isabs(path))


# A program only named like a shell (`./evil/bash`) is not one: judging its
# third word in place of the whole line would let it run anything.
def trusted(program: str) -> bool:
    return (
        os.path.basename(program) in SHELLS
        and os.path.isabs(program)
        and os.path.realpath(program) in shells()
    )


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
