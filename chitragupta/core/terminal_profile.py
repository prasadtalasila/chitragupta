"""What `init` and the release write so a terminal session runs the policy
hook: the hook entries, the deny-only static rules, and OpenCode's plugin.
Computes dicts only; never writes this repository's own config."""

import copy
import json
import os
import shlex
from pathlib import Path

from chitragupta.core.policy import decide, homes, network, opencode
from chitragupta.core.policy.terminal import Harness

PROFILED = (".claude/settings.json", ".codex/hooks.json", ".opencode/opencode.json")
MARKER = "chitragupta.terminal_hook"
TIMEOUT = 10
CODEX_MATCHER = "Bash|apply_patch|Edit|Write"
LEDGER = "content/ledger.sqlite"
PLUGIN = Path(__file__).with_name("terminal_plugin.js")

# Exit 2 on any failure, an import of chitragupta included: Claude Code and
# Codex fail open on exit 1. One line with no double quote, for Windows.
GUARD = (
    "import os,runpy,sys;"
    "sys.excepthook=lambda t,v,b:(sys.stderr.write('chitragupta: the terminal policy hook"
    " failed ('+t.__name__+'); refused. Run chitragupta doctor.'+chr(10)),sys.stderr.flush(),"
    "os._exit(2));"
    f"runpy.run_module('{MARKER}',run_name='__main__',alter_sys=True)"
)


def launcher_argv(harness: Harness, python: str | None, root: Path | None) -> list[str]:
    where = ["--root", str(root)] if root else []
    return [python or "python", "-I", "-c", GUARD, harness, *where]


def _quoted(word: str) -> str:
    return f'"{word}"' if os.name == "nt" else shlex.quote(word)


def hook_command(harness: Harness, python: str | None, root: Path | None) -> str:
    return " ".join(_quoted(word) for word in launcher_argv(harness, python, root))


def _commands() -> list[str]:
    chains = [(verb,) for verb in sorted(decide.DENIED_VERBS)]
    chains += sorted(decide.DENIED_PAIRS) + sorted(decide.DENIED_LEAVES)
    found = []
    for layer, *rest in chains:
        tail = " ".join(rest)
        for spelling in (f"python -m chitragupta.{layer}", f"chitragupta {layer}", f"cg {layer}"):
            found.append(f"{spelling} {tail}".rstrip())
    found += sorted(network.NETWORK)
    found += [f"git {verb}" for verb in sorted(network.GIT_NETWORK)]
    return found


def _paths() -> list[str]:
    ledger = [LEDGER, f"{LEDGER}-wal", f"{LEDGER}-shm"]
    agent = [f"{home}/**" for home in decide.AGENT_HOMES]
    return ["**/*.bib", "papers/**", *ledger, *agent, *homes.INSTRUCTIONS, *opencode.ROOT_CONFIGS]


def claude_deny() -> list[str]:
    rules = [f"Bash({command}:*)" for command in _commands()]
    rules += [f"{tool}({path})" for path in _paths() for tool in ("Edit", "Write")]
    return [*rules, "WebFetch", "WebSearch"]


def opencode_deny() -> dict[str, dict[str, str]]:
    return {
        "bash": {f"{command}*": "deny" for command in _commands()},
        "edit": dict.fromkeys(_paths(), "deny"),
    }


def _entry(harness: Harness, matcher: str, python: str | None, root: Path | None) -> dict:
    hook = {"type": "command", "command": hook_command(harness, python, root), "timeout": TIMEOUT}
    return {"matcher": matcher, "hooks": [hook]}


def _ours(entry: object) -> bool:
    hooks = entry.get("hooks") if isinstance(entry, dict) else None
    return isinstance(hooks, list) and any(
        isinstance(hook, dict) and MARKER in str(hook.get("command", "")) for hook in hooks
    )


def _hooked(current: dict, entry: dict) -> dict:
    out = copy.deepcopy(current)
    events = out.setdefault("hooks", {})
    kept = [old for old in events.get("PreToolUse", []) if not _ours(old)]
    events["PreToolUse"] = [*kept, entry]
    return out


def _claude(current: dict, python: str | None, root: Path | None) -> dict:
    out = _hooked(current, _entry("claude", "*", python, root))
    permissions = out.setdefault("permissions", {})
    deny = permissions.setdefault("deny", [])
    deny.extend(rule for rule in claude_deny() if rule not in deny)
    return out


def _patterns(value: object) -> dict:
    if isinstance(value, dict):
        return dict(value)
    return {"*": value} if isinstance(value, str) else {}


def _opencode(current: dict) -> dict:
    out = copy.deepcopy(current)
    permission = _patterns(out.get("permission"))
    deny = opencode_deny()
    bash = {key: value for key, value in _patterns(permission.get("bash")).items() if key != "*"}
    permission["bash"] = {"*": "ask", **bash, **deny["bash"]}
    permission["edit"] = {**_patterns(permission.get("edit")), **deny["edit"]}
    permission["webfetch"] = "deny"
    out["permission"] = permission
    return out


def merged(rel: str, current: dict, python: str | None, root: Path | None) -> dict:
    if rel == PROFILED[0]:
        return _claude(current, python, root)
    if rel == PROFILED[1]:
        return _hooked(current, _entry("codex", CODEX_MATCHER, python, root))
    if rel == PROFILED[2]:
        return _opencode(current)
    raise ValueError(rel)


def extra_files(python: str | None, root: Path | None) -> dict[str, bytes]:
    policy = {"argv": launcher_argv("opencode", python, root)}
    return {
        ".opencode/plugins/chitragupta-policy.js": PLUGIN.read_bytes(),
        ".opencode/chitragupta/policy.json": (json.dumps(policy, indent=2) + "\n").encode(),
    }
