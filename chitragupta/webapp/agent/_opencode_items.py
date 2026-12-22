"""What the OpenCode reader yields besides events, the events it builds,
and how it names a call. Pure."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from chitragupta.core.policy import opencode_calls as oa
from chitragupta.webapp.agent._approval import shown
from chitragupta.webapp.agent.adapter import event, mapping
from chitragupta.webapp.agent.events import Choice, ModelOption

ABORTED = "MessageAbortedError"
BY_INTERRUPT = "Refused: the turn was interrupted before the person answered."
NO_TOOL = "OpenCode asked about a call it did not name, so the webapp refused it."
NO_INPUT = "OpenCode asked about a call whose input never arrived, so the webapp refused it."
QUESTION = "The webapp cannot answer the agent's questions; reply in the conversation."
UNASKED_TOOLS = frozenset({"invalid"})
TRIPPED = "A tool ran without asking: `{tool}`. The turn was stopped."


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


def error(message: str, agent: str | None = None) -> dict:
    return event("error", agent, message=message, fatal=False)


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


def options(found: object) -> list[ModelOption]:
    """`GET /config/providers`' models, each named `provider/model` as
    OpenCode's own config names it, with its variants as efforts."""
    listed: list[ModelOption] = []
    for provider in mapping(found).get("providers") or []:
        source = as_text(provider["id"])
        for name, model in mapping(provider.get("models")).items():
            shown = as_text(mapping(model).get("name")) or name
            listed.append(
                {
                    "id": f"{source}/{name}",
                    "name": f"{shown} ({as_text(provider.get('name')) or source})",
                    "resolved": None,
                    "efforts": list(mapping(mapping(model).get("variants"))),
                }
            )
    return listed


def chosen(choice: Choice) -> dict:
    """What a prompt's body carries for `choice`; a model's own id may hold a `/`."""
    if not choice["model"]:
        return {}
    provider, _, model = choice["model"].partition("/")
    body: dict = {"model": {"providerID": provider, "modelID": model}}
    return body | ({"variant": choice["effort"]} if choice["effort"] else {})


_PARTS = ("message.updated", "message.part.delta", "message.part.updated")
_SESSIONS = ("session.created", "session.error", "session.idle")
HANDLED = frozenset((*_PARTS, *_SESSIONS, "permission.asked", "question.asked"))


def call_key(props: Mapping) -> tuple[str, str]:
    call = mapping(props.get("tool")).get("callID")
    return as_text(props.get("sessionID")), as_text(call)


def ran(info: Mapping) -> str | None:
    """The model an assistant message ran on, named as `options` names it."""
    # A summary is written by OpenCode's compaction, which may use another model.
    if info.get("summary") or not info.get("modelID"):
        return None
    return f"{as_text(info.get('providerID'))}/{as_text(info.get('modelID'))}"
