"""The terminal policy `chitragupta init` writes, as `doctor` reports it (#1332)."""

import json
import os
import shlex
import subprocess
import tomllib
from pathlib import Path

from chitragupta.core import programs, terminal_profile

POLICY_PROBE_TIMEOUT = 30
OPENCODE_POLICY = ".opencode/chitragupta/policy.json"
HARNESS_OF = {
    terminal_profile.PROFILED[0]: "Claude Code",
    terminal_profile.PROFILED[1]: "Codex",
    terminal_profile.PROFILED[2]: "OpenCode",
}


def _carries_policy(rel: str, root: Path, data: object) -> bool:
    if rel == terminal_profile.PROFILED[2]:
        return (root / OPENCODE_POLICY).is_file() and isinstance(data, dict)
    return terminal_profile.MARKER in json.dumps(data)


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


def _interpreter_fault(interpreter: str) -> bool:
    resolved = programs.resolve_program(interpreter)
    if resolved is None:
        return True
    try:
        probe = subprocess.run(
            [resolved, "-I", "-c", f"import {terminal_profile.MARKER}"],
            capture_output=True,
            timeout=POLICY_PROBE_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return True
    return probe.returncode != 0


def _codex_trusted(root: Path) -> bool:
    home = os.environ.get("CODEX_HOME")
    config = (Path(home) if home else Path.home() / ".codex") / "config.toml"
    try:
        state = tomllib.loads(config.read_text(encoding="utf-8"))["hooks"]["state"]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    prefix = f"{root.resolve() / '.codex' / 'hooks.json'}:"
    return any(
        key.startswith(prefix) and isinstance(table, dict) and "trusted_hash" in table
        for key, table in state.items()
    )


def check(root: Path) -> list[str]:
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
    interpreter = _recorded_interpreter(root)
    if interpreter and interpreter != "python" and _interpreter_fault(interpreter):
        found.append(
            f"[policy] the hook interpreter {interpreter} cannot import chitragupta "
            "-- run chitragupta init again"
        )
    if "Codex" in present and not _codex_trusted(root):
        found.append(
            "[policy] Codex has not trusted .codex/hooks.json -- open the project in Codex "
            "and trust its hooks"
        )
    if found:
        return found
    if not present:
        return []
    return [f"[ok] terminal policy present for {', '.join(present)}"]
