"""Which launcher configs a project carries, one per harness. OpenCode's plugin refuses writes
itself when the gate cannot start, so it names a harness but is no launcher config.
"""

import json
from pathlib import Path

from chitragupta.core import hook_launchers

HARNESSES = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json"}
CONFIGS = tuple(HARNESSES.values())
OPENCODE_PLUGIN = ".opencode/plugins/chitragupta-gate.js"
GATE_HOOK = "citation_gate_hook.py"
GATE_EVENT = "PostToolUse"


def present(root: Path) -> list[Path]:
    return [root / rel for rel in CONFIGS if (root / rel).is_file()]


def harnesses(root: Path) -> list[str]:
    found = [name for name, rel in HARNESSES.items() if (root / rel).is_file()]
    if (root / OPENCODE_PLUGIN).is_file():
        found.append("opencode")
    return found


def faults(root: Path) -> list[str]:
    found = [
        f"{path.relative_to(root).as_posix()}: {fault}"
        for path in present(root)
        for fault in hook_launchers.faults(path)
    ]
    return list(dict.fromkeys(found))


def _gated(path: Path) -> bool:
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))["hooks"][GATE_EVENT]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return GATE_HOOK in json.dumps(entries)


def ungated(root: Path) -> list[str]:
    """The launcher configs under which a written draft meets no citation gate."""
    return [path.relative_to(root).as_posix() for path in present(root) if not _gated(path)]
