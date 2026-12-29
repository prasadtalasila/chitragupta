"""Can the hooks this repository registers actually start?

A hook whose launcher does not resolve fails silently, and the citation gate is the only automatic
enforcement of the citekey rule, so drafts would land ungated.
Reads the launcher config, never a payload. Imports only `programs` and `import_probe`: `config`
raises without a `config.toml`, which would break the preflight in a fresh clone.
"""

import json
import os
import re
import shlex
import shutil
from collections.abc import Iterator
from pathlib import Path

import chitragupta
from chitragupta.core import import_probe, programs


def _project_root() -> Path:
    """A deliberate copy of config.py's marker walk, since config cannot be imported here. Not from
    `__file__`: installed, that is site-packages.
    """
    for candidate in (Path.cwd().resolve(), *Path.cwd().resolve().parents):
        if (candidate / "config.toml").is_file():
            return candidate
    return Path(chitragupta.__file__).resolve().parent.parent


SETTINGS = _project_root() / ".claude" / "settings.json"


def faults(settings_path: Path = SETTINGS) -> list[str]:
    """Registered hook commands that cannot start. Absent or unreadable settings mean nothing to
    check. A clean result says each launcher *can* start, never that the harness spawned one.
    """
    try:
        events = json.loads(Path(settings_path).read_text(encoding="utf-8"))["hooks"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    hooks = list(_registered(events))
    found = [fault for hook in hooks for fault in _launcher_fault(hook)]
    launchers = dict.fromkeys(name for name in map(_program_name, hooks) if name)
    env = import_probe.probe_env(settings_path)
    # Only a checkout's own root: an installed project's root was found by walking cwd and is not
    # trusted.
    root = Path(settings_path).resolve().parent.parent if env is None else None
    for program in launchers:
        if import_probe.is_python_interpreter(program) and import_probe.is_bare_command(program):
            fault = import_probe.import_fault(program, env)
            if fault:
                found.append(fault)  # pragma: no cover-windows
            else:
                found.extend(
                    import_probe.version_faults(program, root, import_probe.probed_version())
                )
    return list(dict.fromkeys(found))


def _registered(events) -> Iterator[dict]:
    for entries in _items(events):
        for entry in _items(entries):
            hooks = _items(entry.get("hooks") if isinstance(entry, dict) else None)
            yield from (hook for hook in hooks if isinstance(hook, dict))


def _items(value) -> list:
    """Empty when it is the wrong shape: each level is the harness's to define, and raising would
    silence the whole preflight report.
    """
    if isinstance(value, dict):
        return list(value.values())
    return list(value) if isinstance(value, list) else []


def _launcher_fault(hook: dict) -> list[str]:
    """An unbraced `$CLAUDE_PROJECT_DIR` expands to nothing in PowerShell, which runs hooks on
    Windows without Git Bash. A bare name is looked up on PATH's absolute entries only, as
    `import_probe.import_fault` does.
    """
    command = hook.get("command")
    program = _program_name(hook)
    if program is None:
        return []
    args = [a for a in _items(hook.get("args")) if isinstance(a, str)]
    text = " ".join([command, *args])
    found = []
    if not import_probe.is_bare_command(program):
        if not shutil.which(program):
            found.append(f"`{program}` is not an executable file, so a hook cannot start.")
    elif not programs.resolve_program(program):
        found.append(f"`{program}` is not on an absolute PATH entry, so a hook cannot start.")
    if "$CLAUDE_PROJECT_DIR" in text.replace("${CLAUDE_PROJECT_DIR}", ""):
        found.append(
            f"`{program}` uses an unbraced $CLAUDE_PROJECT_DIR, which the "
            "shell expands rather than the harness (docs/HOOKS.md)."
        )
    return found


def _program_name(hook: dict) -> str | None:
    """Exec form when `args` is present, else the command's first word. None if it names nothing."""
    command = hook.get("command")
    if not isinstance(command, str) or not command.split():
        return None
    return command if "args" in hook else _first_word(command)


_QUOTED = re.compile(r'\s*"([^"]+)"')


def _first_word(command: str) -> str:
    if os.name == "nt":
        quoted = _QUOTED.match(command)
        return quoted.group(1) if quoted else command.split()[0]
    try:
        return shlex.split(command)[0] or command.split()[0]
    except ValueError:
        return command.split()[0]
