"""Claude Code's stream-json, read into the agent's items. Pure."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.policy.claude_calls import NETWORK, READS, WRITES, action
from chitragupta.webapp.agent._approval import shown
from chitragupta.webapp.agent.adapter import (
    ApprovalRequest,
    Background,
    Echoed,
    Item,
    Reported,
    Unprompted,
    Withdrawn,
    mapping,
)
from chitragupta.webapp.agent.events import ModelOption

OUTPUT_LIMIT = 16 * 1024

# The first key present names the call on its card.
_SUBJECTS = {
    **{tool: (key,) for tool, key in {**READS, **WRITES, **NETWORK}.items()},
    "Bash": ("command",),
    "Glob": ("path", "pattern"),
    "Grep": ("path", "pattern"),
    "Skill": ("skill",),
    "Agent": ("description",),
}


@dataclass(frozen=True)
class Reply:
    message: dict


@dataclass(frozen=True)
class Listed:
    options: list[ModelOption]


def _text(value: object) -> str:
    return value if isinstance(value, str) else "" if value is None else str(value)


def subject(tool: str, tool_input: Mapping[str, object], root: Path | None = None) -> str:
    found = (_text(tool_input.get(key)) for key in _SUBJECTS.get(tool, ()))
    named = next((value for value in found if value), tool)
    return shown(named, root) if tool in READS or tool in WRITES else named


def _event(kind: str, agent: object, **fields: object) -> dict:
    return {"kind": kind, "seq": 0, "agent": agent if isinstance(agent, str) else None, **fields}


def _output(content: object) -> tuple[str, bool]:
    if isinstance(content, list):
        content = "\n".join(
            block["text"]
            for block in content
            if isinstance(block, dict) and isinstance(block.get("text"), str)
        )
    data = _text(content).encode("utf-8", "surrogatepass")
    if len(data) <= OUTPUT_LIMIT:
        return _text(content), False
    return data[:OUTPUT_LIMIT].decode("utf-8", "ignore"), True


def _blocks(message: Mapping) -> list[dict]:
    content = (message.get("message") or {}).get("content")
    return (
        [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
    )


def _stop(result: Mapping) -> str:
    if not result.get("is_error"):
        return "done"
    return "interrupted" if _text(result.get("terminal_reason")).startswith("aborted") else "error"


def _option(model: Mapping) -> ModelOption:
    efforts = model.get("supportedEffortLevels")
    return {
        "id": _text(model.get("value")),
        "name": _text(model.get("displayName")) or _text(model.get("value")),
        "resolved": _text(model.get("resolvedModel")) or None,
        "efforts": [_text(each) for each in efforts] if isinstance(efforts, list) else [],
    }


def _listed(models: object) -> Listed:
    listed = models if isinstance(models, list) else []
    options = [_option(model) for model in listed if isinstance(model, dict)]
    return Listed([option for option in options if option["id"]])


@dataclass
class Reader:
    root: Path | None = None
    session_id: str | None = None
    running: bool = False
    pending: dict[str, ApprovalRequest] = field(default_factory=dict)
    background: bool = False
    model: str | None = None
    # Claude Code can begin a turn of its own just before it reads a prompt. It echoes a prompt when
    # it reads it, so a turn that is over while the echo is due was not the prompt's.
    echo_due: bool = False
    # This process has echoed one: waiting on a Claude Code that never does would not end.
    echoes: bool = False
    # Such a turn's end was not told.
    held: bool = False

    def asked(self, text: str) -> None:
        # A slash command it runs by itself, as `/cost`, is not echoed.
        self.running, self.held = True, False
        self.echo_due = not text.lstrip().startswith("/")

    def stopped(self) -> list[Item]:
        """A turn whose end was held back ends at Stop: its prompt may never be read."""
        return self._ended("interrupted") if self.held else []

    def _ended(self, stop: str) -> list[Item]:
        self.running = self.echo_due = self.held = False
        return [_event("turn_end", None, stop=stop, session_id=self.session_id, resume=None)]

    def read(self, message: Mapping) -> list[Item | Reply]:
        handler = getattr(self, "_" + _text(message.get("type")), None)
        return handler(message) if handler else []

    def lost(self, stop: str) -> list[Item]:
        """What a process that ended mid-turn leaves."""
        found: list[Item] = [Withdrawn(request, "closed") for request in self.pending]
        self.pending.clear()
        if self.background:
            self.background = False
            found.append(Background(()))
        self.echoes = False
        return [*found, *self._ended(stop)] if self.running else found

    def _system(self, message: Mapping) -> list[Item | Reply]:
        if message.get("subtype") == "init":
            self.session_id = _text(message.get("session_id")) or self.session_id
            asked, self.running = self.running, True
            return [] if asked else [Unprompted()]
        if message.get("subtype") != "background_tasks_changed":
            return []
        tasks = message.get("tasks")
        found = tasks if isinstance(tasks, list) else []
        ids = tuple(_text(task.get("task_id")) if isinstance(task, dict) else "" for task in found)
        self.background = bool(ids)
        return [Background(ids)]

    def _stream_event(self, message: Mapping) -> list[Item | Reply]:
        delta = (message.get("event") or {}).get("delta") or {}
        if delta.get("type") != "text_delta":
            return []
        return [_event("text", message.get("agent_id"), delta=_text(delta.get("text")))]

    def _reported(self, message: Mapping) -> list[Item | Reply]:
        model = _text(mapping(message.get("message")).get("model"))
        subagent = message.get("agent_id") or message.get("parent_tool_use_id")
        if subagent or model in ("", "<synthetic>", self.model):
            return []
        self.model = model
        return [Reported(model)]

    def _assistant(self, message: Mapping) -> list[Item | Reply]:
        agent = message.get("agent_id")
        found = self._reported(message)
        for block in _blocks(message):
            if block.get("type") == "tool_use":
                tool, tool_input = _text(block.get("name")), block.get("input") or {}
                found.append(
                    _event(
                        "command",
                        agent,
                        call=_text(block.get("id")),
                        tool=tool,
                        subject=subject(tool, tool_input, self.root),
                    )
                )
            # A subagent's text is never streamed as deltas; the parent's always is.
            elif block.get("type") == "text" and message.get("parent_tool_use_id"):
                found.append(_event("text", agent, delta=_text(block.get("text"))))
        return found

    def _user(self, message: Mapping) -> list[Item | Reply]:
        if message.get("isReplay"):
            due, self.echo_due, self.held = self.echo_due, False, False
            self.echoes = self.echoes or due
            return [Echoed()] if due else []
        found: list[Item | Reply] = []
        for block in _blocks(message):
            if block.get("type") == "tool_result":
                output, truncated = _output(block.get("content"))
                call, ok = _text(block.get("tool_use_id")), not block.get("is_error")
                found.append(
                    _event(
                        "result",
                        message.get("agent_id"),
                        call=call,
                        ok=ok,
                        output=output,
                        truncated=truncated,
                    )
                )
        return found

    def _result(self, message: Mapping) -> list[Item | Reply]:
        self.session_id = _text(message.get("session_id")) or self.session_id
        stop = _stop(message)
        if self.echo_due and self.echoes and stop == "done":
            self.held = True
            return []
        return self._ended(stop)

    def _control_request(self, message: Mapping) -> list[Item | Reply]:
        request, body = _text(message.get("request_id")), message.get("request") or {}
        if body.get("subtype") != "can_use_tool":
            return _unknown(request, _text(body.get("subtype")))
        tool, tool_input = _text(body.get("tool_name")), body.get("input") or {}
        found = ApprovalRequest(
            request=request,
            call=body.get("tool_use_id"),
            agent=body.get("agent_id"),
            tool=tool,
            input=tool_input,
            action=action(tool, tool_input),
        )
        self.pending[request] = found
        return [found]

    def _control_cancel_request(self, message: Mapping) -> list[Item | Reply]:
        request = _text(message.get("request_id"))
        return [Withdrawn(request)] if self.pending.pop(request, None) else []

    def _control_response(self, message: Mapping) -> list[Item | Reply | Listed]:
        response = message.get("response") or {}
        if response.get("subtype") != "error":
            if not _text(response.get("request_id")).startswith("initialize"):
                return []
            return [_listed(mapping(response.get("response")).get("models"))]
        why = _text(response.get("error")) or "no reason given"
        return [_event("error", None, message=f"Claude Code refused a request: {why}", fatal=False)]


def _unknown(request: str, subtype: str) -> list[Item | Reply]:
    refused = f"the chitragupta webapp does not answer {subtype or 'this'} requests"
    reply = {
        "type": "control_response",
        "response": {"subtype": "error", "request_id": request, "error": refused},
    }
    text = f"Claude Code sent a request the webapp does not know ({subtype}); it was refused."
    return [Reply(reply), _event("error", None, message=text, fatal=False)]


def answer(request: ApprovalRequest, allow: bool, message: str) -> dict:
    if allow:
        response = {"behavior": "allow", "updatedInput": dict(request.input)}
    else:
        response = {"behavior": "deny", "message": message}
    return {
        "type": "control_response",
        "response": {"subtype": "success", "request_id": request.request, "response": response},
    }


def prompt(text: str) -> dict:
    return {
        "type": "user",
        "message": {"role": "user", "content": text},
        "parent_tool_use_id": None,
        "session_id": "",
    }


def control(request: str, subtype: str, **fields: object) -> dict:
    return {
        "type": "control_request",
        "request_id": request,
        "request": {"subtype": subtype, **fields},
    }
