"""Codex's app-server messages, read into the agent's items, and an approval
request into the `Action`s `decide_all` judges. Pure: no I/O, no process."""

import re
import shlex
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.policy.decide import Action, Command, Network, Tool, WriteFile
from chitragupta.webapp.agent.adapter import ApprovalRequest, Item, Withdrawn

OUTPUT_LIMIT = 16 * 1024
# Items that run nothing. Every other type that is not a call below ran
# without an approval request, and trips the tripwire.
QUIET = frozenset({"userMessage", "hookPrompt", "agentMessage", "reasoning", "plan"})
QUIET |= {"contextCompaction"}
CALLS = frozenset({"commandExecution", "fileChange", "collabAgentToolCall"})
SHELLS = frozenset({"sh", "bash", "zsh"})
POWERSHELLS = frozenset({"powershell", "powershell.exe", "pwsh", "pwsh.exe"})
REFUSING: dict[str, dict] = {
    "item/permissions/requestApproval": {"permissions": {}, "scope": "turn"},
    "mcpServer/elicitation/request": {"action": "decline"},
    "item/tool/requestUserInput": {"answers": {}},
    "applyPatchApproval": {"decision": "denied"},
    "execCommandApproval": {"decision": "denied"},
}
UNSUPPORTED = -32601
STOPS = {"completed": "done", "interrupted": "interrupted"}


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


def _event(kind: str, agent: str | None, **fields: object) -> dict:
    return {"kind": kind, "seq": 0, "agent": agent, **fields}


def _error(message: str, agent: str | None = None) -> dict:
    return _event("error", agent, message=message, fatal=False)


def reply(rpc: object, result: object) -> dict:
    return {"jsonrpc": "2.0", "id": rpc, "result": result}


def answer(rpc: object, allow: bool) -> dict:
    return reply(rpc, {"decision": "accept" if allow else "decline"})


def unwrap(command: str) -> str:
    """The line inside Codex's login-shell wrapper; anything else whole."""
    try:
        words = shlex.split(command)
    except ValueError:
        return command
    if len(words) != 3:
        return command
    program = re.split(r"[\\/]", words[0])[-1].lower()
    if program in SHELLS and words[1] in ("-lc", "-c"):
        return words[2]
    if program in POWERSHELLS and words[1].lower() == "-command":
        return words[2]
    return command


def _clipped(text: str) -> tuple[str, bool]:
    data = text.encode("utf-8", "surrogatepass")
    if len(data) <= OUTPUT_LIMIT:
        return text, False
    return data[:OUTPUT_LIMIT].decode("utf-8", "ignore"), True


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
    waiting: dict[str, str] = field(default_factory=dict)
    changes: dict[str, list] = field(default_factory=dict)
    streamed: set[str] = field(default_factory=set)
    tripped: set[str] = field(default_factory=set)
    # Items Codex asked about: a command or patch that outputs or completes
    # without one ran unjudged, so it trips.
    asked: set[str] = field(default_factory=set)

    def _agent(self, params: Mapping) -> str | None:
        thread = params.get("threadId")
        return thread if isinstance(thread, str) and thread != self.thread_id else None

    def _shown(self, path: str) -> str:
        found = Path(path)
        return found.relative_to(self.root).as_posix() if found.is_relative_to(self.root) else path

    def notification(self, message: Mapping) -> list[Item | Reply | Tripped]:
        params = message.get("params") or {}
        method = as_text(message.get("method"))
        handler = getattr(self, "_" + re.sub(r"\W", "_", method), None)
        return handler(params) if handler else []

    def lost(self, stop: str) -> list[Item]:
        """What a process that ended leaves: its requests withdrawn, and a
        running turn ended with `stop`."""
        found: list[Item] = [Withdrawn(key, "closed") for key in self.pending]
        self.pending.clear()
        self.waiting.clear()
        if self.running:
            self.running = False
            found.append(_event("turn_end", None, stop=stop, session_id=self.thread_id))
        return found

    def _turn_started(self, params: Mapping) -> list:
        if params.get("threadId") == self.thread_id:
            self.turn_id = as_text((params.get("turn") or {}).get("id")) or self.turn_id
            self.running = True
        return []

    def _turn_completed(self, params: Mapping) -> list:
        if params.get("threadId") != self.thread_id:
            return []
        self.running, self.turn_id = False, None
        stop = STOPS.get(as_text((params.get("turn") or {}).get("status")), "error")
        return [_event("turn_end", None, stop=stop, session_id=self.thread_id)]

    def _item_agentMessage_delta(self, params: Mapping) -> list:
        self.streamed.add(as_text(params.get("itemId")))
        return [_event("text", self._agent(params), delta=as_text(params.get("delta")))]

    def _error(self, params: Mapping) -> list:
        if params.get("willRetry"):
            return []
        said = as_text((params.get("error") or {}).get("message")) or "no reason given"
        return [_error(f"Codex reported an error: {said}", self._agent(params))]

    def _trip(self, item: Mapping, params: Mapping) -> list:
        key = as_text(item.get("id"))
        if key in self.tripped:
            return []
        self.tripped.add(key)
        thread, turn = params.get("threadId"), params.get("turnId")
        return [Tripped(as_text(item.get("type")), thread, turn)]

    def _unasked(self, kind: str, call: str, params: Mapping) -> list:
        if call in self.asked or call in self.tripped:
            return []
        refused = _event(
            "refusal",
            self._agent(params),
            call=call,
            subject=kind,
            reason="unasked",
            message="Refused: Codex ran this call without asking the webapp.",
            by="policy",
        )
        item = {"id": call, "type": f"{kind} with no approval request"}
        return [refused, *self._trip(item, params)]

    def _item_commandExecution_outputDelta(self, params: Mapping) -> list:
        return self._unasked("commandExecution", as_text(params.get("itemId")), params)

    def _item_fileChange_outputDelta(self, params: Mapping) -> list:
        return self._unasked("fileChange", as_text(params.get("itemId")), params)

    def _item_autoApprovalReview_started(self, params: Mapping) -> list:
        return self._trip({"id": "", "type": "autoApprovalReview"}, params)

    def _item_started(self, params: Mapping) -> list:
        item, agent = params.get("item") or {}, self._agent(params)
        kind, call = as_text(item.get("type")), as_text(item.get("id"))
        if kind == "commandExecution":
            subject = unwrap(as_text(item.get("command")))
            return [_event("command", agent, call=call, tool="shell", subject=subject)]
        if kind == "fileChange":
            self.changes[call] = list(item.get("changes") or [])
            subject = ", ".join(self._shown(p) for p in _paths(self.changes[call]))
            return [_event("command", agent, call=call, tool="apply_patch", subject=subject)]
        if kind == "collabAgentToolCall":
            tool = as_text(item.get("tool"))
            subject = (as_text(item.get("prompt")).splitlines() or [""])[0]
            tool = "Agent" if tool == "spawnAgent" else tool
            return [_event("command", agent, call=call, tool=tool, subject=subject)]
        return [] if kind in QUIET else self._trip(item, params)

    def _item_completed(self, params: Mapping) -> list:
        item, agent = params.get("item") or {}, self._agent(params)
        kind, call, status = as_text(item.get("type")), as_text(item.get("id")), item.get("status")
        if kind == "agentMessage":
            whole = as_text(item.get("text"))
            seen = call in self.streamed
            self.streamed.discard(call)
            return [] if seen or not whole else [_event("text", agent, delta=whole)]
        if kind not in CALLS:
            return [] if kind in QUIET else self._trip(item, params)
        if call in self.tripped:
            return []
        if kind != "collabAgentToolCall" and call not in self.asked:
            return self._unasked(kind, call, params)
        self.asked.discard(call)
        changes = self.changes.pop(call, [])
        if status == "declined":
            return []
        ok = status == "completed" and (kind != "commandExecution" or item.get("exitCode") == 0)
        shown = "\n".join(self._shown(p) for p in _paths(changes))
        output, cut = _clipped(as_text(item.get("aggregatedOutput")) if not changes else shown)
        return [_event("result", agent, call=call, ok=ok, output=output, truncated=cut)]

    def _item_fileChange_patchUpdated(self, params: Mapping) -> list:
        item = as_text(params.get("itemId"))
        if item not in self.changes:
            return []
        stale = [key for key, waiting in self.waiting.items() if waiting == item]
        found: list = []
        for key in stale:
            found += [Reply(answer(self.pending.pop(key), False)), Withdrawn(key, "policy")]
            del self.waiting[key]
        return found

    def request(self, message: Mapping) -> list[Item | Reply]:
        rpc, method = message.get("id"), as_text(message.get("method"))
        params = message.get("params") or {}
        key = f"{self.generation}.{rpc}"
        self.asked.add(as_text(params.get("itemId")))
        if method == "item/commandExecution/requestApproval":
            return self._asked(key, rpc, params, "shell", (self._command(params),))
        if method == "item/fileChange/requestApproval":
            return self._patch(key, rpc, params)
        refused = _event(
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

    def _command(self, params: Mapping) -> Action:
        if params.get("networkApprovalContext"):
            return Network("shell")
        if params.get("kind") == "writeStdin":
            return Tool("write_stdin")
        line = unwrap(as_text(params.get("command")))
        cwd = as_text(params.get("cwd"))
        if cwd and Path(cwd) != self.root:
            return Command(f"cd {shlex.quote(cwd)} && {line}")
        return Command(line)

    def _patch(self, key: str, rpc: object, params: Mapping) -> list[Item | Reply]:
        item = as_text(params.get("itemId"))
        paths = _paths(self.changes.get(item, []))
        why = None if paths else "a patch it had not announced, or with no changes"
        why = "a patch asking to widen the sandbox" if params.get("grantRoot") else why
        if why is not None:
            refused = f"Codex asked to apply {why}; it was declined."
            return [Reply(answer(rpc, False)), _error(refused, self._agent(params))]
        actions = tuple(WriteFile(path) for path in dict.fromkeys(paths))
        return self._asked(key, rpc, params, "apply_patch", actions)

    def _asked(self, key, rpc, params: Mapping, tool: str, actions: tuple) -> list[Item | Reply]:
        call = as_text(params.get("itemId")) or None
        self.pending[key] = rpc
        self.waiting[key] = call or ""
        found = ApprovalRequest(key, call, self._agent(params), tool, params, actions[0], actions)
        return [found]

    def take(self, key: str) -> object | None:
        self.waiting.pop(key, None)
        return self.pending.pop(key, None)
