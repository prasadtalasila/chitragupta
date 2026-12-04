"""Turns one harness call into the terminal policy's answer, in that harness's shape (#1332)."""

import json
import os
import shlex
from collections.abc import Mapping
from pathlib import Path

import chitragupta
from chitragupta.core import agent_layout, config
from chitragupta.core.policy import (
    claude_calls,
    codex_calls,
    homes,
    opencode_calls,
    terminal,
)
from chitragupta.core.policy import decide as policy
from chitragupta.core.policy.actions import Action, Command, Layout, ReadFile, Tool, WriteFile

PACKAGE_WRITE = (
    "The chitragupta package in this project runs this hook, so the agent may not write it."
)
TERMINAL_REFUSALS = {
    opencode_calls.OWN_SKILL: (
        "Refused: OpenCode's own `customize-opencode` skill changes its configuration, "
        "which the agent may not do under the terminal policy."
    ),
    opencode_calls.SEARCH_REACHES: (
        "Refused: this search could read files the terminal policy keeps from the agent "
        "(an OpenCode home, a `.codex` directory or chitragupta's runtime folder). Search a "
        "directory inside the project's root that holds none of them, such as `content`."
    ),
    opencode_calls.UNREADABLE_PATCH: (
        "Refused: the patch names no file the terminal policy can read. Send one "
        "`*** Begin Patch` envelope with `*** Add File:`, `*** Update File:` or "
        "`*** Delete File:` headers."
    ),
}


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


def _cwd(payload: dict) -> Path:
    named = payload.get("cwd")
    return Path(named) if isinstance(named, str) and os.path.isabs(named) else Path.cwd()


def _elsewhere(cwd: Path, root: Path) -> bool:
    return cwd.resolve() != root.resolve()


def _opencode_args(tool: str, args: object, cwd: Path, root: Path) -> object:
    if not isinstance(args, dict):
        return args
    placed = dict(args)
    if tool == "bash":
        workdir = placed.get("workdir")
        if isinstance(workdir, str) and workdir:
            placed["workdir"] = os.path.join(cwd, workdir)
        elif _elsewhere(cwd, root):
            placed["workdir"] = str(cwd)
    elif tool in ("glob", "grep"):
        path = placed.get("path")
        placed["path"] = os.path.join(cwd, path) if isinstance(path, str) and path else str(cwd)
    return placed


def _anchored(path: str, layout: Layout) -> bool:
    return not path or os.path.isabs(path) or homes.expanded(path, layout.home) != path


# Relative paths and lines run where the session is, not at the root `decide` judges from.
def _placed(action: Action, harness: str, cwd: Path, layout: Layout) -> Action:
    match action:
        case ReadFile(path) if not _anchored(path, layout):
            return ReadFile(os.path.join(cwd, path))
        case WriteFile(path) if not _anchored(path, layout):
            return WriteFile(os.path.join(cwd, path))
        case Command(line) if harness != "opencode" and _elsewhere(cwd, layout.root):
            return Command(f"cd {shlex.quote(str(cwd))} && {line}")
    return action


def _converted(
    harness: str, payload: dict, cwd: Path, layout: Layout, webapp: bool
) -> tuple[Action, ...] | opencode_calls.Refused:
    if harness == "claude":
        return (claude_calls.action(payload["tool_name"], payload["tool_input"]),)
    if harness == "codex":
        return codex_calls.actions(payload["tool_name"], payload["tool_input"])
    if payload["tool"] == "task" and not webapp:
        return (Tool("Agent"),)
    args = _opencode_args(payload["tool"], payload["args"], cwd, layout.root)
    return opencode_calls.actions(payload["tool"], args, layout.root, layout=layout)


def _actions(
    harness: str, payload: dict, layout: Layout, webapp: bool
) -> tuple[Action, ...] | opencode_calls.Refused:
    cwd = _cwd(payload)
    found = _converted(harness, payload, cwd, layout, webapp)
    if isinstance(found, opencode_calls.Refused):
        if webapp:
            return found
        return opencode_calls.Refused(TERMINAL_REFUSALS.get(found.message, found.message))
    return tuple(_placed(action, harness, cwd, layout) for action in found)


def package_dir() -> Path:
    return Path(chitragupta.__file__).resolve().parent


def _writes_the_package(found: tuple[Action, ...], layout: Layout) -> bool:
    package = package_dir()
    if not package.is_relative_to(layout.root.resolve()):
        return False
    return any(
        isinstance(action, WriteFile)
        and policy._within_folded(policy._resolved(layout, action.path), package)
        for action in found
    )


def decide(harness: str, payload: dict, environ: Mapping[str, str]) -> tuple[str, str, int]:
    root = config.discover_project_root()
    if root is None:
        raise RuntimeError("no project found")
    layout = agent_layout.terminal_layout(root)
    webapp = terminal.in_webapp(environ) is not None
    found = _actions(harness, payload, layout, webapp)
    if isinstance(found, opencode_calls.Refused):
        answer = terminal.Answer("deny", found.message)
    elif _writes_the_package(found, layout):
        answer = terminal.Answer("deny", PACKAGE_WRITE)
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
