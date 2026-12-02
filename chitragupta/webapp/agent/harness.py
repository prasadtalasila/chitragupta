"""Which harness `chitragupta webapp` runs, and whether it is installed.
Both checks run before the server binds."""

import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import launcher_configs
from chitragupta.core.refusals import ToolMissing, UsageRefused

NAMES = ("claude", "codex", "opencode")
TITLES = {"claude": "Claude Code", "codex": "Codex", "opencode": "OpenCode"}
PROGRAMS = {"claude": "claude"}

NONE = "this project is set up for no agent; choose one with {flags}"
SEVERAL = "this project is set up for more than one agent ({names}); choose one with {flags}"
UNCHOSEN = "no agent was chosen; choose one with {flags}"
UNAVAILABLE = "{title} is not available in the webapp yet; use --agent claude"
MISSING = (
    "{title} is not installed: there is no `{program}` on PATH. "
    "Install it, or add its directory to PATH"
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
    if name not in PROGRAMS:
        raise UsageRefused(UNAVAILABLE.format(title=title))
    found = shutil.which(PROGRAMS[name])
    if found is None:
        raise ToolMissing(MISSING.format(title=title, program=PROGRAMS[name]), exit_code=2)
    return Harness(name, title, (found,))
