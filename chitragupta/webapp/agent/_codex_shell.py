"""A Codex command request into the `Action` `decide` judges: the line
unwrapped from Codex's login shell, and a working directory other than
the root named with `cd`. Pure."""

import re
import shlex
from collections.abc import Mapping
from pathlib import Path

from chitragupta.core.policy.decide import Action, Command, Network, Tool

SHELLS = frozenset({"sh", "bash", "zsh"})
POWERSHELLS = frozenset({"powershell", "powershell.exe", "pwsh", "pwsh.exe"})


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def unwrap(command: str) -> str:
    """The line inside Codex's login-shell wrapper; anything else whole."""
    try:
        words = shlex.split(command)
    except ValueError:
        return command
    if len(words) != 3:
        return command
    program = re.split(r"[\\/]", words[0])[-1].lower()
    if program in SHELLS and words[1] in ("-lc", "-c"):
        return words[2]
    if program in POWERSHELLS and words[1].lower() == "-command":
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
