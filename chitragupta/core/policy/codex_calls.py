"""A Codex tool call into the actions `decide_all` judges. Pure; imports
only `core/policy/`."""

from collections.abc import Mapping

from chitragupta.core.policy.actions import Action, Command, Tool, WriteFile
from chitragupta.core.policy.opencode_calls import UNREADABLE_PATCH, Refused, headers


def actions(tool_name: str, tool_input: Mapping[str, object]) -> tuple[Action, ...] | Refused:
    if tool_name == "Bash":
        return (Command(str(tool_input.get("command") or "")),)
    if tool_name == "apply_patch":
        found = headers(str(tool_input.get("command") or ""))
        if found is None:
            return Refused(UNREADABLE_PATCH)
        return tuple(WriteFile(path) for path in dict.fromkeys(path for _, path in found))
    return (Tool(tool_name),)
