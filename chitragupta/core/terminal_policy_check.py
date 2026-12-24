"""The terminal policy `chitragupta init` writes, as `doctor` reports it."""

import json
import os
import re
import shlex
import sys
import tomllib
from pathlib import Path

import chitragupta
from chitragupta.core import programs, terminal_profile

OPENCODE_PLUGIN = ".opencode/plugins/chitragupta-policy.js"
OPENCODE_POLICY = ".opencode/chitragupta/policy.json"
# Codex's hash of a hook is its own; doctor cannot recompute it, so a record
# for an older hook reads the same as one for the current hook.
CODEX_TRUST = (
    "[ok] a Codex trust record exists for the policy hook (Codex skips it if the hook "
    "changed since; re-trust after chitragupta init)"
)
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


_QUOTED_WORD = re.compile(r'"([^"]*)"|(\S+)')


# `terminal_profile.quoted` writes double quotes on Windows, where shlex misreads backslashes.
def _words(command: str) -> list[str]:
    if os.name == "nt":
        return [quoted or bare for quoted, bare in _QUOTED_WORD.findall(command)]
    try:
        return shlex.split(command)
    except ValueError:
        return command.split()


def _policy_argv(root: Path) -> list[str] | None:
    try:
        argv = json.loads((root / OPENCODE_POLICY).read_text(encoding="utf-8"))["argv"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return [str(word) for word in argv] if isinstance(argv, list) and argv else None


def _hook_commands(root: Path, rel: str) -> list[str]:
    try:
        settings = json.loads((root / rel).read_text(encoding="utf-8"))
        return [
            hook["command"]
            for entry in settings["hooks"]["PreToolUse"]
            for hook in entry["hooks"]
            if terminal_profile.MARKER in hook["command"]
        ]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def _recorded_argvs(root: Path) -> list[list[str]]:
    argvs = [_policy_argv(root) or []]
    for rel in terminal_profile.PROFILED[:2]:
        argvs.extend(_words(command) for command in _hook_commands(root, rel))
    return argvs


# Every config's, not the first found: each harness starts its own hook.
def _recorded_interpreters(root: Path) -> list[str]:
    return list(dict.fromkeys(argv[0] for argv in _recorded_argvs(root) if argv))


def _recorded_roots(root: Path) -> list[str]:
    argvs = _recorded_argvs(root)
    return list(
        dict.fromkeys(
            argv[at + 1] for argv in argvs for at, word in enumerate(argv[:-1]) if word == "--root"
        )
    )


def _spelled(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


# `python` and `python3` in one venv's bin are one interpreter; the same
# base reached from another venv's bin is not.
def _same_interpreter(one: str, other: str) -> bool:
    if _spelled(one) == _spelled(other):
        return True
    same_bin = _spelled(os.path.dirname(one)) == _spelled(os.path.dirname(other))
    return same_bin and os.path.samefile(one, other)


def _same_dir(one: str | Path, other: str | Path) -> bool:
    return os.path.normcase(os.path.realpath(one)) == os.path.normcase(os.path.realpath(other))


# Two venvs' `python` links to one base interpreter import different packages.
def _interpreter_fault(interpreter: str) -> str | None:
    path = Path(interpreter)
    if not (path.is_file() and os.access(path, os.X_OK)):
        return (
            f"[policy] the hook interpreter {interpreter} cannot be run "
            "-- run chitragupta init again"
        )
    if not _same_interpreter(interpreter, sys.executable):
        return (
            f"[policy] the hook interpreter {interpreter} is not this chitragupta's "
            f"({sys.executable}) -- run chitragupta init again"
        )
    package = Path(chitragupta.__file__).parent
    if not (package / "terminal_hook.py").is_file():
        return (
            f"[policy] this chitragupta ({package}) has no terminal_hook.py, so the hook "
            "cannot start -- reinstall chitragupta and run chitragupta init again"
        )
    return None


def _root_faults(root: Path) -> list[str]:
    return [
        f"[policy] the terminal policy names another project's root ({named}) "
        "-- run chitragupta init"
        for named in _recorded_roots(root)
        if not _same_dir(named, root)
    ]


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
    hooks_file = root.resolve() / ".codex" / "hooks.json"
    prefix = os.path.normcase(f"{hooks_file}:pre_tool_use:")
    return any(
        os.path.normcase(key).startswith(prefix)
        and isinstance(table, dict)
        and "trusted_hash" in table
        for key, table in state.items()
    )


# This repository's own agent config is left unprofiled. A release zip carries the same package and
# pyproject.toml, but neither `tests/` nor `.github/`.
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


def _configs(root: Path) -> tuple[list[str], list[str]]:
    found, present = [], []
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
    return found, present


def check(root: Path) -> list[str]:
    if _source_checkout(root):
        return []
    found, present = _configs(root)
    found.extend(_root_faults(root))
    faults = [_launch_fault(interpreter) for interpreter in _recorded_interpreters(root)]
    found.extend(fault for fault in faults if fault)
    if "Codex" in present and not _codex_trusted(root):
        found.append(
            "[policy] Codex has not trusted the PreToolUse hook in .codex/hooks.json -- "
            "open the project in Codex and trust its hooks"
        )
    if found:
        return found
    if not present:
        return []
    ok = [f"[ok] terminal policy present for {', '.join(present)}"]
    return [*ok, CODEX_TRUST] if "Codex" in present else ok
