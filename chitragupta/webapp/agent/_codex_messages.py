"""Codex's app-server messages, read into the agent's items, and an approval
request into the `Action`s `decide_all` judges. Pure: no I/O, no process."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.policy.actions import WriteFile
from chitragupta.webapp.agent import _codex_shell as shell
from chitragupta.webapp.agent._approval import shown
from chitragupta.webapp.agent._codex_calls import Calls, Key
from chitragupta.webapp.agent._codex_children import Children
from chitragupta.webapp.agent.adapter import (
    ApprovalRequest,
    Item,
    Reported,
    Withdrawn,
    event,
    mapping,
)
from chitragupta.webapp.agent.events import ModelOption

OUTPUT_LIMIT = 16 * 1024
# Items that run nothing. Every other type that is not a call below ran
# without an approval request, and trips the tripwire.
QUIET = frozenset({"userMessage", "hookPrompt", "agentMessage", "reasoning", "plan"})
QUIET |= {"contextCompaction"}
CALLS = frozenset({"commandExecution", "fileChange", "collabAgentToolCall"})
REFUSING: dict[str, dict] = {
    "item/permissions/requestApproval": {"permissions": {}, "scope": "turn"},
    "mcpServer/elicitation/request": {"action": "decline"},
    "item/tool/requestUserInput": {"answers": {}},
    "applyPatchApproval": {"decision": "denied"},
    "execCommandApproval": {"decision": "denied"},
}
UNSUPPORTED = -32601
STOPS = {"completed": "done", "interrupted": "interrupted"}
NOTIFIED = {
    "turn/started": "_turn_started",
    "turn/completed": "_turn_completed",
    "item/started": "_item_started",
    "item/completed": "_item_completed",
    "item/agentMessage/delta": "_text_delta",
    "item/commandExecution/outputDelta": "_command_output",
    "item/fileChange/outputDelta": "_patch_output",
    "item/fileChange/patchUpdated": "_patch_updated",
    "item/autoApprovalReview/started": "_auto_review",
    "model/rerouted": "_rerouted",
    "error": "_error",
}


@dataclass(frozen=True)
class Reply:
    message: dict


@dataclass(frozen=True)
class Tripped:
    kind: str
    thread: str | None
    turn: str | None


def as_text(value: object) -> str:
    return value if isinstance(value, str) else "" if value is None else str(value)


def _error(message: str, agent: str | None = None) -> dict:
    return event("error", agent, message=message, fatal=False)


def reply(rpc: object, result: object) -> dict:
    return {"jsonrpc": "2.0", "id": rpc, "result": result}


def answer(rpc: object, allow: bool) -> dict:
    return reply(rpc, {"decision": "accept" if allow else "decline"})


def option(model: Mapping) -> ModelOption:
    efforts = model.get("supportedReasoningEfforts")
    named = [as_text(mapping(each).get("reasoningEffort")) for each in efforts or []]
    name = as_text(model.get("model"))
    return {
        "id": name,
        "name": as_text(model.get("displayName")) or name,
        "resolved": None,
        "efforts": [each for each in named if each],
    }


def clipped(text: str) -> tuple[str, bool]:
    data = text.encode("utf-8", "surrogatepass")
    if len(data) <= OUTPUT_LIMIT:
        return text, False
    return data[:OUTPUT_LIMIT].decode("utf-8", "ignore"), True


def _key(params: Mapping, call: object) -> Key:
    return as_text(params.get("threadId")), as_text(call)


def _paths(changes: list) -> list[str]:
    found: list[str] = []
    for change in changes:
        kind = change.get("kind") or {}
        found += [as_text(change.get("path"))]
        found += [as_text(kind["move_path"])] if kind.get("move_path") else []
    return found


@dataclass
class Reader:
    root: Path
    thread_id: str | None = None
    turn_id: str | None = None
    running: bool = False
    generation: int = 0
    pending: dict[str, object] = field(default_factory=dict)
    waiting: dict[str, Key] = field(default_factory=dict)
    changes: dict[str, list] = field(default_factory=dict)
    streamed: set[str] = field(default_factory=set)
    calls: Calls = field(default_factory=Calls)
    children: Children = field(default_factory=Children)

    def _agent(self, params: Mapping) -> str | None:
        thread = params.get("threadId")
        return thread if isinstance(thread, str) and thread != self.thread_id else None

    def notification(self, message: Mapping) -> list[Item | Reply | Tripped]:
        params = message.get("params") or {}
        method = as_text(message.get("method"))
        handler = NOTIFIED.get(method)
        found = getattr(self, handler)(params) if handler else []
        return [*found, *self.children.seen(method, params, self.thread_id)]

    # What a process that ended leaves: its requests withdrawn, its spawned
    # agents ended, and a running turn ended with `stop`.
    def lost(self, stop: str) -> list[Item]:
        found: list[Item] = [Withdrawn(key, "closed") for key in self.pending]
        found += self.children.lost()
        self.pending.clear()
        self.waiting.clear()
        self.calls.forget()
        if self.running:
            self.running = False
            found.append(event("turn_end", None, stop=stop, session_id=self.thread_id, resume=None))
        return found

    def _rerouted(self, params: Mapping) -> list:
        model = as_text(params.get("toModel"))
        return [Reported(model)] if model and params.get("threadId") == self.thread_id else []

    def _turn_started(self, params: Mapping) -> list:
        if params.get("threadId") == self.thread_id:
            self.turn_id = as_text((params.get("turn") or {}).get("id")) or self.turn_id
            self.running = True
        return []

    def _turn_completed(self, params: Mapping) -> list:
        self.calls.end_turn(as_text(params.get("threadId")))
        if params.get("threadId") != self.thread_id:
            return []
        self.running, self.turn_id = False, None
        stop = STOPS.get(as_text((params.get("turn") or {}).get("status")), "error")
        return [event("turn_end", None, stop=stop, session_id=self.thread_id, resume=None)]

    def _text_delta(self, params: Mapping) -> list:
        self.streamed.add(as_text(params.get("itemId")))
        return [event("text", self._agent(params), delta=as_text(params.get("delta")))]

    def _error(self, params: Mapping) -> list:
        if params.get("willRetry"):
            return []
        said = as_text((params.get("error") or {}).get("message")) or "no reason given"
        return [_error(f"Codex reported an error: {said}", self._agent(params))]

    def _trip(self, item: Mapping, params: Mapping) -> list:
        if not self.calls.first_trip(_key(params, item.get("id"))):
            return []
        thread, turn = params.get("threadId"), params.get("turnId")
        return [Tripped(as_text(item.get("type")), thread, turn)]

    def _unasked(self, kind: str, call: str, params: Mapping) -> list:
        if _key(params, call) in self.calls.tripped:
            return []
        refused = event(
            "refusal",
            self._agent(params),
            call=call,
            subject=kind,
            reason="unasked",
            message="Refused: Codex ran this call without asking the webapp.",
            by="policy",
        )
        item = {"id": call, "type": f"{kind} the webapp did not allow"}
        return [refused, *self._trip(item, params)]

    def _output(self, kind: str, params: Mapping) -> list:
        call = as_text(params.get("itemId"))
        return (
            [] if self.calls.may_output(_key(params, call)) else self._unasked(kind, call, params)
        )

    def _command_output(self, params: Mapping) -> list:
        return self._output("commandExecution", params)

    def _patch_output(self, params: Mapping) -> list:
        return self._output("fileChange", params)

    def _auto_review(self, params: Mapping) -> list:
        review = (
            params.get("reviewId") or params.get("itemId") or (params.get("item") or {}).get("id")
        )
        review = f"{as_text(params.get('turnId'))}/{as_text(review)}" if review else ""
        return self._trip({"id": review, "type": "autoApprovalReview"}, params)

    def _item_started(self, params: Mapping) -> list:
        item, agent = params.get("item") or {}, self._agent(params)
        kind, call = as_text(item.get("type")), as_text(item.get("id"))
        if kind == "commandExecution":
            subject = shell.unwrap(as_text(item.get("command")))
            return [event("command", agent, call=call, tool="shell", subject=subject)]
        if kind == "fileChange":
            self.changes[call] = list(item.get("changes") or [])
            subject = ", ".join(shown(p, self.root) for p in _paths(self.changes[call]))
            return [event("command", agent, call=call, tool="apply_patch", subject=subject)]
        if kind == "collabAgentToolCall":
            tool = as_text(item.get("tool"))
            subject = (as_text(item.get("prompt")).splitlines() or [""])[0]
            tool = "Agent" if tool == "spawnAgent" else tool
            return [event("command", agent, call=call, tool=tool, subject=subject)]
        return [] if kind in QUIET else self._trip(item, params)

    def _item_completed(self, params: Mapping) -> list:
        item, agent = params.get("item") or {}, self._agent(params)
        kind, call, status = as_text(item.get("type")), as_text(item.get("id")), item.get("status")
        if kind == "agentMessage":
            whole = as_text(item.get("text"))
            seen = call in self.streamed
            self.streamed.discard(call)
            return [] if seen or not whole else [event("text", agent, delta=whole)]
        if kind not in CALLS:
            return [] if kind in QUIET else self._trip(item, params)
        key = _key(params, call)
        if call and key in self.calls.tripped:
            return []
        if kind != "collabAgentToolCall" and not self.calls.finished(key, status):
            return self._unasked(kind, call, params)
        changes = self.changes.pop(call, [])
        if status == "declined":
            said = self.calls.refusal(key)
            failed = {"call": call, "ok": False, "output": said, "truncated": False}
            return [] if said is None else [event("result", agent, **failed)]
        ok = status == "completed" and (kind != "commandExecution" or item.get("exitCode") == 0)
        paths = "\n".join(shown(p, self.root) for p in _paths(changes))
        output, cut = clipped(as_text(item.get("aggregatedOutput")) if not changes else paths)
        return [event("result", agent, call=call, ok=ok, output=output, truncated=cut)]

    def _patch_updated(self, params: Mapping) -> list:
        item = as_text(params.get("itemId"))
        if item not in self.changes:
            return []
        stale = [key for key, waiting in self.waiting.items() if waiting[1] == item]
        return [
            i
            for key in stale
            for i in (Reply(answer(self.take(key, False), False)), Withdrawn(key, "policy"))
        ]

    def request(self, message: Mapping) -> list[Item | Reply]:
        rpc, method = message.get("id"), as_text(message.get("method"))
        params = message.get("params") or {}
        key = f"{self.generation}.{rpc}"
        if method == "item/commandExecution/requestApproval":
            return self._asked(key, rpc, params, "shell", (shell.action(params, self.root),))
        if method == "item/fileChange/requestApproval":
            return self._patch(key, rpc, params)
        refused = event(
            "refusal",
            self._agent(params),
            call=params.get("itemId"),
            subject=method or "an unnamed request",
            reason="unsupported",
            message=f"Refused: the webapp does not answer Codex's {method or 'unnamed'} request.",
            by="policy",
        )
        if method in REFUSING:
            return [Reply(reply(rpc, REFUSING[method])), refused]
        error = {"code": UNSUPPORTED, "message": "not supported by the chitragupta webapp"}
        return [Reply({"jsonrpc": "2.0", "id": rpc, "error": error}), refused]

    def _patch(self, key: str, rpc: object, params: Mapping) -> list[Item | Reply]:
        item = as_text(params.get("itemId"))
        paths = _paths(self.changes.get(item, []))
        why = None if paths else "a patch it had not announced, or with no changes"
        why = "a patch asking to widen the sandbox" if params.get("grantRoot") else why
        if why is not None:
            refused = f"Codex asked to apply {why}; it was declined."
            self.calls.decline(_key(params, item), refused if paths else "")
            return [Reply(answer(rpc, False)), _error(refused, self._agent(params))]
        actions = tuple(WriteFile(path) for path in dict.fromkeys(paths))
        return self._asked(key, rpc, params, "apply_patch", actions)

    def _asked(self, key, rpc, params: Mapping, tool: str, actions: tuple) -> list[Item | Reply]:
        call = as_text(params.get("itemId")) or None
        self.pending[key] = rpc
        self.waiting[key] = _key(params, call)
        self.calls.ask(self.waiting[key])
        found = ApprovalRequest(key, call, self._agent(params), tool, params, actions[0], actions)
        return [found]

    def take(self, key: str, allow: bool, message: str = "") -> object | None:
        """The JSON-RPC id to answer, once; records the verdict, and for a
        decline what the call was told."""
        self.calls.answer(self.waiting.pop(key, ("", "")), allow, message)
        return self.pending.pop(key, None)
