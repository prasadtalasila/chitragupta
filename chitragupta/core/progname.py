"""What `--help` should call this command, from `sys.argv[0]`.

Tests and `python -m chitragupta.<layer>` call a layer's `main()` directly, so a value passed down
would be absent there. No `config` import, which raises without a `config.toml`, so `--help` always
prints.
"""

import os
import re
import shlex
import sys

# Matched exactly: a prefix test would match `chitragupta-old` or other `cg*` programs.
CONSOLE_SCRIPTS = ("chitragupta", "cg")
_WINDOWS = os.name == "nt"


def prog_for(layer: str) -> str:
    """`.exe` is stripped, as Windows appends it."""
    invoked = os.path.basename(sys.argv[0])
    root, ext = os.path.splitext(invoked)
    if ext.lower() == ".exe":
        invoked = root
    if invoked in CONSOLE_SCRIPTS:
        return f"{invoked} {layer}" if layer else invoked
    return f"python -m chitragupta.{layer}" if layer else "python -m chitragupta"


def prog_for_command(name: str) -> str:
    """For a command with no `python -m chitragupta.<name>` module, such as `webapp`."""
    return f"{prog_for('')} {name}"


# The one word shape cmd.exe and PowerShell both read literally; a space is safe in double quotes.
_PLAIN_ON_WINDOWS = re.compile(r"[A-Za-z0-9_./:\\ -]+")


def shell_line(words: list[str], *, windows: bool = _WINDOWS) -> "str | None":
    """A command a person pastes into this platform's shell, every word reading back as itself.
    No quoting is safe in both cmd.exe and PowerShell, so on Windows a word with any other
    character gives None, and the caller says in words what to run.
    """
    if not windows:
        return shlex.join(words)
    if not all(_PLAIN_ON_WINDOWS.fullmatch(word) for word in words):
        return None
    return " ".join(f'"{word}"' if " " in word else word for word in words)
