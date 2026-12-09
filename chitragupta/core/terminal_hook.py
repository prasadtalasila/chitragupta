"""Turns one harness call into the terminal policy's answer, in that harness's shape (#1332)."""

import contextlib
import json
import os
import time
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import chitragupta
from chitragupta.core import agent_layout, config, security_log
from chitragupta.core.policy import (
    claude_calls,
    codex_calls,
    homes,
    opencode_calls,
    terminal,
)
from chitragupta.core.policy import decide as policy
from chitragupta.core.policy.actions import Action, Layout, ReadFile, Tool, WriteFile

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


def _opencode_args(tool: str, args: object, cwd: Path) -> tuple[object, Path]:
    if not isinstance(args, dict):
        return args, cwd
    placed = dict(args)
    if tool == "bash":
        workdir = placed.pop("workdir", None)
        if isinstance(workdir, str) and workdir:
            cwd = Path(os.path.join(cwd, workdir))
    elif tool in ("glob", "grep"):
        path = placed.get("path")
        placed["path"] = os.path.join(cwd, path) if isinstance(path, str) and path else str(cwd)
    return placed, cwd


def _anchored(path: str, layout: Layout) -> bool:
    return not path or os.path.isabs(path) or homes.expanded(path, layout.home) != path


# Relative paths run where the session is, not at the root `decide` judges from.
def _placed(action: Action, cwd: Path, layout: Layout) -> Action:
    match action:
        case ReadFile(path) if not _anchored(path, layout):
            return ReadFile(os.path.join(cwd, path))
        case WriteFile(path) if not _anchored(path, layout):
            return WriteFile(os.path.join(cwd, path))
    return action


def _converted(
    harness: str, payload: dict, cwd: Path, layout: Layout, webapp: bool
) -> tuple[tuple[Action, ...] | opencode_calls.Refused, Path]:
    if harness == "claude":
        return (claude_calls.action(payload["tool_name"], payload["tool_input"]),), cwd
    if harness == "codex":
        return codex_calls.actions(payload["tool_name"], payload["tool_input"]), cwd
    if payload["tool"] == "task" and not webapp:
        return (Tool("Agent"),), cwd
    args, cwd = _opencode_args(payload["tool"], payload["args"], cwd)
    return opencode_calls.actions(payload["tool"], args, layout.root, layout=layout), cwd


# A line's relative words are read from its directory, carried in the layout
# rather than written into the line, so its text is judged as the agent wrote it.
def _actions(
    harness: str, payload: dict, layout: Layout, webapp: bool
) -> tuple[tuple[Action, ...] | opencode_calls.Refused, Layout]:
    found, cwd = _converted(harness, payload, _cwd(payload), layout, webapp)
    if cwd.resolve() != layout.root.resolve():
        layout = replace(layout, cwd=cwd)
    if isinstance(found, opencode_calls.Refused):
        if webapp:
            return found, layout
        return opencode_calls.Refused(TERMINAL_REFUSALS.get(found.message, found.message)), layout
    return tuple(_placed(action, cwd, layout) for action in found), layout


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


def call_id(payload: dict) -> str | None:
    for key in ("tool_use_id", "call_id", "call"):
        if isinstance(payload.get(key), str):
            return payload[key]
    return None


def _session(payload: dict) -> str | None:
    for key in ("session_id", "session"):
        if isinstance(payload.get(key), str):
            return payload[key]
    return None


def _tool(harness: str, payload: dict) -> str:
    return str(payload.get("tool" if harness == "opencode" else "tool_name", ""))


def _cwd_shown(layout: Layout) -> str:
    base = layout.base.resolve()
    root = layout.root.resolve()
    return base.relative_to(root).as_posix() if base.is_relative_to(root) else str(base)


def _logged(harness, payload, found, layout, answer, started) -> None:
    actions = () if isinstance(found, opencode_calls.Refused) else found
    security_log.write(
        layout.root,
        {
            "event": "decision",
            "id": call_id(payload),
            "surface": "terminal",
            "harness": harness,
            "session": _session(payload),
            "mode": "strict",
            "scope": "terminal",
            "cwd": _cwd_shown(layout),
            "call": security_log.call(actions, _tool(harness, payload)),
            "verdict": answer.verdict,
            "reason": answer.reason,
            "row": None,
            "offered": [],
            "message": answer.message,
            "ms": round((time.monotonic() - started) * 1000),
        },
    )


def decide(harness: str, payload: dict, environ: Mapping[str, str]) -> tuple[str, str, int]:
    started = time.monotonic()
    root = config.discover_project_root()
    if root is None:
        raise RuntimeError("no project found")
    layout = agent_layout.terminal_layout(root)
    webapp = terminal.in_webapp(environ) is not None
    found, layout = _actions(harness, payload, layout, webapp)
    if isinstance(found, opencode_calls.Refused):
        answer = terminal.Answer("deny", found.message, "refused")
    elif _writes_the_package(found, layout):
        answer = terminal.Answer("deny", PACKAGE_WRITE, "package_write")
    else:
        answer = terminal.answer(found, harness, environ, layout)
    # Inside a webapp session the server logs every call it judges. Logging
    # never changes a verdict, so nothing it raises reaches the answer.
    if not webapp:
        with contextlib.suppress(Exception):
            _logged(harness, payload, found, layout, answer, started)
    if harness == "opencode":
        return json.dumps({"deny": answer.verdict == "deny", "message": answer.message}), "", 0
    if harness == "claude":
        if answer.verdict == "pass":
            return "", "", 0
        return claude_output(answer.verdict, answer.message), "", 0
    if answer.verdict == "deny":
        return claude_output("deny", answer.message), answer.message, 2
    return "", "", 0


def ran(harness: str, payload: dict, environ: Mapping[str, str]) -> None:
    root = config.discover_project_root()
    if root is None or terminal.in_webapp(environ) is not None:
        return
    event = {"event": "ran", "id": call_id(payload), "harness": harness}
    security_log.write(root, {**event, "session": _session(payload)})
