"""The terminal policy `chitragupta init` writes, as `doctor` reports it (#1332)."""

import json
import os
import shlex
import sys
import tomllib
from pathlib import Path

from chitragupta.core import programs, terminal_profile

OPENCODE_PLUGIN = ".opencode/plugins/chitragupta-policy.js"
OPENCODE_POLICY = ".opencode/chitragupta/policy.json"
NO_PYTHON = "[policy] no `python` on PATH, so the terminal policy hook cannot start"
HARNESS_OF = {
    terminal_profile.PROFILED[0]: "Claude Code",
    terminal_profile.PROFILED[1]: "Codex",
    terminal_profile.PROFILED[2]: "OpenCode",
}


def _carries_policy(rel: str, root: Path, data: object) -> bool:
    if rel == terminal_profile.PROFILED[2]:
        return (
            isinstance(data, dict)
            and (root / OPENCODE_POLICY).is_file()
            and (root / OPENCODE_PLUGIN).is_file()
        )
    hooks = data.get("hooks") if isinstance(data, dict) else None
    entries = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
    return isinstance(entries, list) and any(terminal_profile.ours(entry) for entry in entries)


def _recorded_interpreter(root: Path) -> str | None:
    try:
        argv = json.loads((root / OPENCODE_POLICY).read_text(encoding="utf-8"))["argv"]
        return str(argv[0])
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        pass
    try:
        settings = json.loads((root / terminal_profile.PROFILED[0]).read_text(encoding="utf-8"))
        for entry in settings["hooks"]["PreToolUse"]:
            for hook in entry["hooks"]:
                if terminal_profile.MARKER in hook["command"]:
                    return shlex.split(hook["command"])[0]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def _interpreter_fault(interpreter: str) -> str | None:
    path = Path(interpreter)
    if not (path.is_file() and os.access(path, os.X_OK)):
        return (
            f"[policy] the hook interpreter {interpreter} cannot be run "
            "-- run chitragupta init again"
        )
    if path.resolve() != Path(sys.executable).resolve():
        return (
            f"[policy] the hook interpreter {interpreter} is not this chitragupta's "
            f"({sys.executable}) -- run chitragupta init again"
        )
    return None


def _codex_trusted(root: Path) -> bool:
    home = os.environ.get("CODEX_HOME")
    config = (Path(home) if home else Path.home() / ".codex") / "config.toml"
    try:
        hooks = tomllib.loads(config.read_text(encoding="utf-8")).get("hooks")
    except (OSError, ValueError):
        return False
    state = hooks.get("state") if isinstance(hooks, dict) else None
    if not isinstance(state, dict):
        return False
    prefix = f"{root.resolve() / '.codex' / 'hooks.json'}:pre_tool_use:"
    return any(
        key.startswith(prefix) and isinstance(table, dict) and "trusted_hash" in table
        for key, table in state.items()
    )


# This repository's own agent config is left unprofiled (decision 2a). A
# release zip carries the same package and pyproject.toml, but neither
# `tests/` nor `.github/`.
def _source_checkout(root: Path) -> bool:
    try:
        project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    except (OSError, ValueError, KeyError):
        return False
    return (
        isinstance(project, dict)
        and project.get("name") == "chitragupta-cli"
        and (root / "chitragupta" / "__init__.py").is_file()
        and (root / "tests").is_dir()
        and (root / ".github").is_dir()
    )


def _launch_fault(interpreter: str | None) -> str | None:
    if not interpreter:
        return None
    if interpreter == "python":
        return None if programs.resolve_program("python") else NO_PYTHON
    return _interpreter_fault(interpreter)


def check(root: Path) -> list[str]:
    if _source_checkout(root):
        return []
    found = []
    present = []
    for rel in terminal_profile.PROFILED:
        path = root / rel
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            found.append(f"[policy] {rel} could not be read ({exc})")
            continue
        if _carries_policy(rel, root, data):
            present.append(HARNESS_OF[rel])
        else:
            found.append(f"[policy] {rel} has no terminal policy -- run chitragupta init")
    fault = _launch_fault(_recorded_interpreter(root))
    if fault:
        found.append(fault)
    if "Codex" in present and not _codex_trusted(root):
        found.append(
            "[policy] Codex has not trusted the PreToolUse hook in .codex/hooks.json -- "
            "open the project in Codex and trust its hooks"
        )
    if found:
        return found
    if not present:
        return []
    return [f"[ok] terminal policy present for {', '.join(present)}"]
