"""Which harness `chitragupta webapp` runs, and whether it is installed.
Both checks run before the server binds."""

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import launcher_configs, programs
from chitragupta.core.refusals import ToolMissing, UsageRefused

NAMES = ("claude", "codex", "opencode")
TITLES = {"claude": "Claude Code", "codex": "Codex", "opencode": "OpenCode"}
PROGRAMS = {"claude": "claude", "codex": "codex", "opencode": "opencode"}
INSTALL = {"codex": "npm install -g @openai/codex", "opencode": "npm install -g opencode-ai"}
# The release whose server the adapter was measured against.
FLOORS = {"codex": (0, 173, 0), "opencode": (1, 19, 6)}
VERSION_TIMEOUT = 30
WINDOWS = sys.platform == "win32"

NONE = "this project is set up for no agent; choose one with {flags}"
SEVERAL = "this project is set up for more than one agent ({names}); choose one with {flags}"
UNCHOSEN = "no agent was chosen; choose one with {flags}"
RIPGREP = (
    "OpenCode needs ripgrep (`rg`) on PATH for its glob, grep and skill tools. "
    "Install the `ripgrep` package (`sudo apt-get install ripgrep`, `brew install ripgrep` "
    "or `winget install BurntSushi.ripgrep.MSVC`), or add its directory to PATH"
)
MISSING = (
    "{title} is not installed: there is no `{program}` on PATH. "
    "Install it{install}, or add its directory to PATH"
)
TOO_OLD = "the webapp needs {title} {floor} or later (found {found})"
SHIM_ONLY = (
    "the webapp runs {title} only as `{program}.exe` on PATH, and found only npm's "
    "`{shim}`, which runs through cmd.exe and is not used; put the directory holding "
    "{title}'s `{program}.exe` on PATH, or use --agent claude"
)

Ask = Callable[[Sequence[str]], str | None]


@dataclass(frozen=True)
class Harness:
    name: str
    title: str
    program: tuple[str, ...]


def _flags(names: Sequence[str]) -> str:
    flags = [f"--agent {name}" for name in names]
    return ", ".join(flags[:-1]) + " or " + flags[-1]


def _chosen(root: Path, ask: Ask | None) -> str:
    found = launcher_configs.harnesses(root)
    if not found:
        raise UsageRefused(NONE.format(flags=_flags(NAMES)))
    if len(found) == 1:
        return found[0]
    if ask is None:
        raise UsageRefused(SEVERAL.format(names=", ".join(found), flags=_flags(found)))
    answer = ask(found)
    if answer not in found:
        raise UsageRefused(UNCHOSEN.format(flags=_flags(found)))
    return answer


def resolve(root: Path, requested: str | None = None, ask: Ask | None = None) -> Harness:
    """The harness named by `--agent`, else the one `root` is set up for;
    `ask` chooses among several, and is `None` without a terminal."""
    name = requested or _chosen(root, ask)
    title = TITLES[name]
    if name in FLOORS:
        program = _floored(name, title, FLOORS[name])
        # Without it OpenCode downloads `rg` from the network, or its calls fail.
        if name == "opencode" and shutil.which("rg") is None:
            raise ToolMissing(RIPGREP, exit_code=2)
        return Harness(name, title, (program,))
    found = shutil.which(PROGRAMS[name])
    if found is None:
        raise _missing(name, title)
    return Harness(name, title, (found,))


def _missing(name: str, title: str) -> ToolMissing:
    install = f" (`{INSTALL[name]}`)" if name in INSTALL else ""
    message = MISSING.format(title=title, program=PROGRAMS[name], install=install)
    return ToolMissing(message, exit_code=2)


def _shim_only(name: str, title: str) -> ToolMissing | None:
    if not WINDOWS:
        return None
    for directory in os.environ.get("PATH", os.defpath).split(os.pathsep):
        shim = os.path.join(directory, PROGRAMS[name] + ".cmd")
        if os.path.isabs(directory) and os.path.isfile(shim):
            message = SHIM_ONLY.format(title=title, program=PROGRAMS[name], shim=shim)
            return ToolMissing(message, exit_code=2)
    return None


# PATH's absolute entries only, and on Windows an `.exe`: a `.cmd` shim
# runs through cmd.exe, which re-parses its arguments.
def _floored(name: str, title: str, floor: tuple[int, ...]) -> str:
    program = programs.resolve_program(PROGRAMS[name])
    if program is None:
        raise _shim_only(name, title) or _missing(name, title)
    try:
        printed = subprocess.run(
            [program, "--version"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=VERSION_TIMEOUT,
            check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        printed = ""
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", printed)
    if match is None or tuple(map(int, match.groups())) < floor:
        found = match.group(0) if match else "unknown"
        wanted = ".".join(map(str, floor))
        raise ToolMissing(TOO_OLD.format(title=title, floor=wanted, found=found), exit_code=2)
    return program
