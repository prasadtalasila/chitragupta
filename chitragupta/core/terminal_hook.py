import json
from collections.abc import Mapping
from pathlib import Path

from chitragupta.core import agent_layout, config
from chitragupta.core.policy import claude_calls, codex_calls, opencode_calls, terminal
from chitragupta.core.policy.actions import Action, Layout


def claude_output(verdict: str, message: str) -> str:
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": verdict,
                "permissionDecisionReason": message,
            }
        }
    )


def _actions(
    harness: str, payload: dict, root: Path, layout: Layout
) -> tuple[Action, ...] | opencode_calls.Refused:
    if harness == "claude":
        return (claude_calls.action(payload["tool_name"], payload["tool_input"]),)
    if harness == "codex":
        return codex_calls.actions(payload["tool_name"], payload["tool_input"])
    return opencode_calls.actions(payload["tool"], payload["args"], root, layout=layout)


def decide(harness: str, payload: dict, environ: Mapping[str, str]) -> tuple[str, str, int]:
    root = config.discover_project_root()
    if root is None:
        raise RuntimeError("no project found")
    layout = agent_layout.terminal_layout(root)
    found = _actions(harness, payload, root, layout)
    if isinstance(found, opencode_calls.Refused):
        answer = terminal.Answer("deny", found.message)
    else:
        answer = terminal.answer(found, harness, environ, layout)
    if harness == "opencode":
        return json.dumps({"deny": answer.verdict == "deny", "message": answer.message}), "", 0
    if harness == "claude":
        if answer.verdict == "pass":
            return "", "", 0
        return claude_output(answer.verdict, answer.message), "", 0
    if answer.verdict == "deny":
        return claude_output("deny", answer.message), answer.message, 2
    return "", "", 0
