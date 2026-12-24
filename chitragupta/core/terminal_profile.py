"""The terminal policy `chitragupta init` and the release zip write for each harness, and the
shipped hook entries `init` adds to a config a person already had.
"""

import copy
import json
import os
import re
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
# A release zip's hook runs the unpacked tree's own package, so an agent
# that could edit it could rewrite the policy that judges it.
RELEASE_PATHS = ("chitragupta/**", "pyproject.toml", "scripts/**")

# Exit 2 on any failure, an import of chitragupta included: Claude Code and
# Codex fail open on exit 1. One line with no double quote, for Windows.
_EXIT_2 = (
    "import os,runpy,sys;"
    "sys.excepthook=lambda t,v,b:(sys.stderr.write('chitragupta: the terminal policy hook"
    " failed ('+t.__name__+'); refused. Run chitragupta doctor.'+chr(10)),sys.stderr.flush(),"
    "os._exit(2));"
)
_RUN = f"runpy.run_module('{MARKER}',run_name='__main__',alter_sys=True)"
GUARD = _EXIT_2 + _RUN
# A release zip runs bare `python`, where -I keeps the unpacked package off sys.path.
RELEASE_GUARD = (
    _EXIT_2 + "from pathlib import Path as P;"
    "c=P(os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd());"
    "r=next((d for d in (c,*c.parents) if (d/'pyproject.toml').is_file()"
    " and (d/'chitragupta'/'__init__.py').is_file()"
    " and (d/'.claude'/'settings.json').is_file()),None);"
    "r and sys.path.insert(0,str(r));" + _RUN
)


class ProfileUnmergeable(ValueError):
    pass


def launcher_argv(
    harness: Harness, python: str | None, root: Path | None, ran: bool = False
) -> list[str]:
    where = ["--root", str(root)] if root else []
    event = ["ran"] if ran else []
    guard = GUARD if python else RELEASE_GUARD
    return [python or "python", "-I", "-c", guard, *event, harness, *where]


def quoted(word: str) -> str:
    return f'"{word}"' if os.name == "nt" else shlex.quote(word)


# The shell exits 127 when the interpreter is gone, which both harnesses
# treat as non-blocking, so any exit but 0 or 2 becomes 2.
def hook_command(harness: Harness, python: str | None, root: Path | None, ran: bool = False) -> str:
    words = " ".join(quoted(word) for word in launcher_argv(harness, python, root, ran))
    return f"{words} || exit 2"


def _commands() -> list[str]:
    chains = [(verb,) for verb in sorted(decide.DENIED_VERBS)]
    chains += sorted(decide.DENIED_PAIRS) + sorted(decide.DENIED_LEAVES)
    found = []
    for layer, *rest in chains:
        tail = " ".join(rest)
        module = f"-m chitragupta.{layer}"
        spellings = (
            f"python {module}",
            f"python -P {module}",
            f"chitragupta {layer}",
            f"cg {layer}",
        )
        found += [f"{spelling} {tail}".rstrip() for spelling in spellings]
    found += sorted(network.NETWORK)
    found += [f"git {verb}" for verb in sorted(network.GIT_NETWORK)]
    return found


def _paths(release: bool) -> list[str]:
    ledger = [LEDGER, f"{LEDGER}-wal", f"{LEDGER}-shm"]
    agent = [f"{home}/**" for home in decide.AGENT_HOMES]
    tree = list(RELEASE_PATHS) if release else []
    return [
        "**/*.bib",
        "papers/**",
        *ledger,
        *agent,
        *homes.INSTRUCTIONS,
        *opencode.ROOT_CONFIGS,
        *tree,
    ]


def _words(command: str) -> tuple[str, str]:
    return command, f"{command} *"


def claude_deny(release: bool = False) -> list[str]:
    rules = [f"Bash({word})" for command in _commands() for word in _words(command)]
    rules += [f"Edit({path})" for path in _paths(release)]
    return [*rules, "WebFetch", "WebSearch"]


# Claude Code matches an Edit rule for every file tool and warns that a
# Write rule never matches, so the ones an older init wrote are removed.
def _stale_writes() -> set[str]:
    return {f"Write({path})" for release in (False, True) for path in _paths(release)}


def opencode_deny(release: bool = False) -> dict[str, dict[str, str]]:
    return {
        "bash": {word: "deny" for command in _commands() for word in _words(command)},
        "edit": dict.fromkeys(_paths(release), "deny"),
    }


def _shaped(rel: str, holder: dict, key: str, kind: type, default: object) -> object:
    value = holder.setdefault(key, default)
    if not isinstance(value, kind):
        raise ProfileUnmergeable(f"{rel}: `{key}` is not a {kind.__name__}; left as it is")
    return value


def _entry(
    harness: Harness, matcher: str, python: str | None, root: Path | None, ran: bool = False
) -> dict:
    command = hook_command(harness, python, root, ran)
    hook = {"type": "command", "command": command, "timeout": TIMEOUT}
    return {"matcher": matcher, "hooks": [hook]}


def ours(entry: object) -> bool:
    hooks = entry.get("hooks") if isinstance(entry, dict) else None
    return isinstance(hooks, list) and any(
        isinstance(hook, dict) and MARKER in str(hook.get("command", "")) for hook in hooks
    )


def _hooked(rel: str, out: dict, entry: dict, event: str = "PreToolUse") -> dict:
    events = _shaped(rel, out, "hooks", dict, {})
    kept = [old for old in _shaped(rel, events, event, list, []) if not ours(old)]
    events[event] = [*kept, entry]
    return out


_SCRIPT = re.compile(r"[\w-]+_hook\.py")


def _registered(hook: object, text: str) -> bool:
    scripts = _SCRIPT.findall(json.dumps(hook))
    if scripts:
        return all(script in text for script in scripts)
    return json.dumps(hook, sort_keys=True) in text


# Appended after the person's own entries, which are never moved or dropped. A hook counts as
# registered by its script's name, so an entry the person edited is not added a second time.
def with_shipped_hooks(rel: str, current: dict, shipped: dict) -> dict:
    if not isinstance(current, dict):
        raise ProfileUnmergeable(f"{rel}: the top level is not an object; left as it is")
    out = copy.deepcopy(current)
    for event, entries in shipped.get("hooks", {}).items():
        mine = _shaped(rel, _shaped(rel, out, "hooks", dict, {}), event, list, [])
        text = json.dumps(mine, sort_keys=True)
        for entry in entries:
            hooks = [hook for hook in entry["hooks"] if not _registered(hook, text)]
            if hooks:
                mine.append({**entry, "hooks": hooks})
    return out


def _claude(rel: str, out: dict, python: str | None, root: Path | None) -> dict:
    permissions = _shaped(rel, out, "permissions", dict, {})
    deny = _shaped(rel, permissions, "deny", list, [])
    stale = _stale_writes()
    deny[:] = [rule for rule in deny if rule not in stale]
    _hooked(rel, out, _entry("claude", "*", python, root))
    _hooked(rel, out, _entry("claude", "*", python, root, ran=True), "PostToolUse")
    deny.extend(rule for rule in claude_deny(python is None) if rule not in deny)
    return out


def _patterns(rel: str, permission: dict, key: str) -> dict:
    value = permission.get(key, {})
    if isinstance(value, str):
        return {"*": value}
    return dict(_shaped(rel, permission, key, dict, {}))


def _ordered(person: dict, ours: dict, missing: str) -> dict:
    kept = {key: value for key, value in person.items() if key not in ours}
    if "*" in kept:
        kept["*"] = "deny" if kept["*"] == "deny" else "ask"
    else:
        kept = {"*": missing, **kept}
    return {**kept, **ours}


def _opencode(rel: str, out: dict, release: bool) -> dict:
    permission = out.setdefault("permission", {})
    if permission == "deny":
        return out
    _shaped(rel, out, "permission", dict, {})
    deny = opencode_deny(release)
    strict = "deny" if permission.get("*") == "deny" else None
    bash = _patterns(rel, permission, "bash")
    edit = _patterns(rel, permission, "edit")
    permission["bash"] = _ordered(bash, deny["bash"], strict or "ask")
    permission["edit"] = _ordered(edit, deny["edit"], strict or "ask")
    permission["webfetch"] = "deny"
    return out


def merged(rel: str, current: dict, python: str | None, root: Path | None) -> dict:
    if not isinstance(current, dict):
        raise ProfileUnmergeable(f"{rel}: the top level is not an object; left as it is")
    out = copy.deepcopy(current)
    if rel == PROFILED[0]:
        return _claude(rel, out, python, root)
    if rel == PROFILED[1]:
        return _hooked(rel, out, _entry("codex", CODEX_MATCHER, python, root))
    if rel == PROFILED[2]:
        return _opencode(rel, out, python is None)
    raise ValueError(rel)


def extra_files(python: str | None, root: Path | None) -> dict[str, bytes]:
    policy = {"argv": launcher_argv("opencode", python, root)}
    return {
        ".opencode/plugins/chitragupta-policy.js": PLUGIN.read_bytes(),
        ".opencode/chitragupta/policy.json": (json.dumps(policy, indent=2) + "\n").encode(),
    }
