"""Which launcher configs a project carries, one per harness. OpenCode's plugin refuses writes
itself when the gate cannot start, so it names a harness but is no launcher config.
"""

from pathlib import Path

from chitragupta.core import hook_launchers

HARNESSES = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json"}
CONFIGS = tuple(HARNESSES.values())
OPENCODE_PLUGIN = ".opencode/plugins/chitragupta-gate.js"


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
