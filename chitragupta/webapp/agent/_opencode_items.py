"""What the OpenCode reader yields besides events, the events it builds,
and how it names a call. Pure."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from chitragupta.webapp.agent import _opencode_actions as oa
from chitragupta.webapp.agent._approval import shown

OUTPUT_LIMIT = 16 * 1024
ABORTED = "MessageAbortedError"
BY_INTERRUPT = "Refused: the turn was interrupted before the person answered."
NO_TOOL = "OpenCode asked about a call it did not name, so the webapp refused it."
NO_INPUT = "OpenCode asked about a call whose input never arrived, so the webapp refused it."
QUESTION = "The webapp cannot answer the agent's questions; reply in the conversation."
UNASKED_TOOLS = frozenset({"invalid"})


@dataclass(frozen=True)
class Reply:
    request: str
    reply: Literal["once", "reject"]
    message: str = ""


@dataclass(frozen=True)
class Held:
    request: str


@dataclass(frozen=True)
class RejectQuestion:
    request: str


@dataclass(frozen=True)
class Tripped:
    tool: str


def as_text(value: object) -> str:
    return value if isinstance(value, str) else ""


def mapping(value: object) -> Mapping:
    return value if isinstance(value, Mapping) else {}


def event(kind: str, agent: str | None, **fields: object) -> dict:
    return {"kind": kind, "seq": 0, "agent": agent, **fields}


def error(message: str, agent: str | None = None) -> dict:
    return event("error", agent, message=message, fatal=False)


def clipped(text: str) -> tuple[str, bool]:
    data = text.encode("utf-8", "surrogatepass")
    if len(data) <= OUTPUT_LIMIT:
        return text, False
    return data[:OUTPUT_LIMIT].decode("utf-8", "ignore"), True


def subject(tool: str, args: Mapping, root: Path) -> str:
    """What a call's `command` and refusal events name: the line, the
    paths relative to the root, the search, or the skill; else the tool."""
    return _named(tool, args, root) or tool


def _named(tool: str, args: Mapping, root: Path) -> str:
    if tool == "bash":
        return as_text(args.get("command"))
    if tool in ("read", "write", "edit"):
        return shown(as_text(args.get("filePath")), root)
    if tool in ("glob", "grep"):
        where = as_text(args.get("path"))
        pattern = as_text(args.get("pattern"))
        return f"{pattern} in {shown(where, root)}" if where else pattern
    if tool == "apply_patch":
        found = oa.actions(tool, args, root)
        paths = [] if isinstance(found, oa.Refused) else [a.path for a in found]
        return ", ".join(shown(path, root) for path in paths)
    return as_text(args.get("name"))


def refusal(agent, call, subject_: str, reason: str, message: str, by: str) -> dict:
    return event(
        "refusal", agent, call=call, subject=subject_, reason=reason, message=message, by=by
    )
