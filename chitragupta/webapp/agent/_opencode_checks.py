"""Whether an `opencode serve` runs under the webapp's policy: the home's
fixed keys as `GET /config` reports them, and the session's ruleset as the
server echoes it. Pure."""

import json
from collections.abc import Mapping, Sequence

# The plugin's known set too: any other tool is denied here and refused there.
KNOWN_TOOLS = frozenset(
    ("bash", "read", "glob", "grep", "edit", "write", "apply_patch")
    + ("skill", "todowrite", "invalid")
)
DENIED_TOOLS = ("webfetch", "websearch", "question")
ASK_ALL = {"permission": "*", "pattern": "*", "action": "ask"}
FIXED = {"share": "disabled", "autoupdate": False, "snapshot": False}


class Refused(Exception):
    pass


def _deny(permission: str, pattern: str = "*") -> dict:
    return {"permission": permission, "pattern": pattern, "action": "deny"}


def _configured(permission: object) -> list[dict]:
    if not isinstance(permission, Mapping):
        return []
    found: list[dict] = []
    for key, value in permission.items():
        if value == "deny":
            found.append(_deny(key))
        elif isinstance(value, Mapping):
            found += [_deny(key, pattern) for pattern, action in value.items() if action == "deny"]
    return found


# Last match wins (OC3): asking first turns every configured allow into an
# ask, and the denies after it keep every configured deny.
def ruleset(config: Mapping, tool_ids: object, mcp: object) -> list[dict]:
    """The session's rules: ask for everything, every deny the merged config
    holds, the tools the webapp never offers, each MCP server, `task`, and
    OpenCode's own skill."""
    rules = [ASK_ALL, *_configured(config.get("permission"))]
    rules += [_deny(tool) for tool in DENIED_TOOLS]
    others = tool_ids if isinstance(tool_ids, list) else []
    rules += [
        _deny(tool)
        for tool in others
        if isinstance(tool, str) and tool not in KNOWN_TOOLS | {*DENIED_TOOLS, "task"}
    ]
    servers = mcp if isinstance(mcp, Mapping) else {}
    rules += [_deny(f"{server}_*") for server in servers]
    return [*rules, _deny("task"), _deny("skill", "customize-opencode")]


def mismatches(config: Mapping) -> list[str]:
    permission = config.get("permission")
    asks = permission.get("*") if isinstance(permission, Mapping) else permission
    found = [(key, config.get(key), want) for key, want in FIXED.items()]
    found.append(('permission["*"]', asks, "ask"))
    return [
        f"{key} is {json.dumps(got)}, not {json.dumps(want)}"
        for key, got, want in found
        if got != want
    ]


def check(found: Sequence[str]) -> None:
    if found:
        raise Refused(
            "OpenCode is not running under the webapp's settings ("
            + "; ".join(found)
            + "), so the webapp will not send it a prompt."
        )


# `PATCH` appends the rules sent to the session's earlier ones (OC6).
def echoed(sent: list[dict], session: Mapping, *, patched: bool) -> bool:
    """Whether the session's echoed ruleset holds the rules sent: equal to
    them, or, after a `PATCH`, ending with them."""
    found = session.get("permission") if isinstance(session, Mapping) else None
    if not isinstance(found, list):
        return False
    return found[len(found) - len(sent) :] == sent if patched else found == sent
