"""What `--help` should call this command, from `sys.argv[0]`.

Tests and `python -m chitragupta.<layer>` call a layer's `main()` directly, so a value passed down
would be absent there. No `config` import, which raises without a `config.toml`, so `--help` always
prints.
"""

import os
import shlex
import subprocess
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


def shell_line(words: list[str]) -> str:
    """A command a person pastes into this platform's shell: each word must read back as itself,
    so a draft name with a space or `;` stays one argument.
    """
    return subprocess.list2cmdline(words) if _WINDOWS else shlex.join(words)
