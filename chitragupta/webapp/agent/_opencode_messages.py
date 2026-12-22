"""`opencode serve`'s events, read into the agent's items, and a permission
request into the `Action`s `decide_all` judges. Pure: no I/O, no process.
The directives in `_opencode_items` tell the adapter what to send."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from chitragupta.core.policy.actions import Layout, Tool
from chitragupta.core.policy import opencode_calls as oa
from chitragupta.webapp.agent import _opencode_items as it
from chitragupta.webapp.agent._codex_calls import REFUSED, Calls, Key
from chitragupta.webapp.agent._codex_messages import clipped
from chitragupta.webapp.agent._opencode_checks import KNOWN_TOOLS
from chitragupta.webapp.agent.adapter import (
    ApprovalRequest,
    Item,
    Reported,
    Withdrawn,
    event,
    mapping,
)


@dataclass
class Reader:
    layout: Layout
    session_id: str | None = None
    running: bool = False
    aborting: bool = False
    failed: bool = False
    children: set[str] = field(default_factory=set)
    assistant: set[str] = field(default_factory=set)
    texts: set[str] = field(default_factory=set)
    streamed: set[str] = field(default_factory=set)
    seen: set[Key] = field(default_factory=set)
    announced: set[Key] = field(default_factory=set)
    # Rejected by the webapp: their failure is its refusal, even after the idle.
    rejected: set[Key] = field(default_factory=set)
    inputs: dict[Key, tuple[str, Mapping]] = field(default_factory=dict)
    held: dict[str, Mapping] = field(default_factory=dict)
    pending: dict[str, Key] = field(default_factory=dict)
    calls: Calls = field(default_factory=Calls)
    model: str | None = None

    def _ours(self, session: object) -> bool:
        return isinstance(session, str) and (session == self.session_id or session in self.children)

    def _agent(self, session: str) -> str | None:
        return None if session == self.session_id else session

    def read(self, event: object) -> list:
        kind = it.as_text(mapping(event).get("type"))
        props = mapping(mapping(event).get("properties"))
        handler = getattr(self, "_" + kind.replace(".", "_"), None)
        return handler(props) if kind in HANDLED else []

    def _session_created(self, props: Mapping) -> list:
        info = mapping(props.get("info"))
        if self._ours(info.get("parentID")) and it.as_text(info.get("id")):
            self.children.add(info["id"])
        return []

    def _message_updated(self, props: Mapping) -> list:
        info = mapping(props.get("info"))
        if self._ours(info.get("sessionID")) and info.get("role") == "assistant":
            self.assistant.add(it.as_text(info.get("id")))
            return self._reported(info)
        return []

    def _reported(self, info: Mapping) -> list:
        provider, model = it.as_text(info.get("providerID")), it.as_text(info.get("modelID"))
        # A summary is written by OpenCode's compaction, which may use another model.
        if info.get("sessionID") != self.session_id or info.get("summary") or not model:
            return []
        name = f"{provider}/{model}"
        changed, self.model = name != self.model, name
        return [Reported(name)] if changed else []

    def _message_part_delta(self, props: Mapping) -> list:
        part = it.as_text(props.get("partID"))
        if props.get("field") != "text" or part not in self.texts:
            return []
        self.streamed.add(part)
        session = it.as_text(props.get("sessionID"))
        return [event("text", self._agent(session), delta=it.as_text(props.get("delta")))]

    def _message_part_updated(self, props: Mapping) -> list:
        part = mapping(props.get("part"))
        session = it.as_text(part.get("sessionID"))
        if not self._ours(session):
            return []
        if part.get("type") == "tool":
            return self._tool(part, session)
        if part.get("type") != "text" or part.get("synthetic"):
            return []
        if it.as_text(part.get("messageID")) not in self.assistant:
            return []
        name = it.as_text(part.get("id"))
        self.texts.add(name)
        if not mapping(part.get("time")).get("end"):
            return []
        self.texts.discard(name)
        whole = it.as_text(part.get("text"))
        if name in self.streamed or not whole:
            self.streamed.discard(name)
            return []
        return [event("text", self._agent(session), delta=whole)]

    def _tool(self, part: Mapping, session: str) -> list:
        tool, key = it.as_text(part.get("tool")), (session, it.as_text(part.get("callID")))
        state = mapping(part.get("state"))
        status, args = state.get("status"), mapping(state.get("input"))
        self.seen.add(key)
        if status == "pending" or key in self.calls.tripped:
            return []
        # A pending part's tool can still become `invalid`; an empty id is
        # never remembered, so it trips every time.
        if tool not in KNOWN_TOOLS or not key[1]:
            return [it.Tripped(tool)] if self.calls.first_trip(key) else []
        if status == "error" and key in self.rejected:
            return self._refused(key)
        if args:
            self.inputs[key] = (tool, args)
        found: list = []
        if key not in self.announced:
            self.announced.add(key)
            line = it.subject(tool, args, self.layout.root)
            agent = self._agent(session)
            found.append(event("command", agent, call=key[1], tool=tool, subject=line))
        if status == "running":
            return found + self._release(key)
        if status in ("completed", "error"):
            return found + self._finished(tool, key, state, status)
        return found

    # A call that completed without the webapp's `once` ran unjudged and
    # trips; one that failed after the webapp's `reject` says nothing more.
    def _finished(self, tool: str, key: Key, state: Mapping, status: str) -> list:
        self.inputs.pop(key, None)
        self.calls.refusal(key)
        verdict = self.calls.verdicts.pop(key, None)
        asks = tool not in it.UNASKED_TOOLS
        if status == "completed" and asks and verdict != "accepted":
            return [it.Tripped(tool)] if self.calls.first_trip(key) else []
        ok = status == "completed" and asks
        said = state.get("output") if status == "completed" else state.get("error")
        output, cut = clipped(it.as_text(said))
        agent = self._agent(key[0])
        return [event("result", agent, call=key[1], ok=ok, output=output, truncated=cut)]

    # A rejected call fails with what the webapp told it, as Codex's does.
    def _refused(self, key: Key) -> list:
        self.rejected.discard(key)
        self.inputs.pop(key, None)
        self.calls.verdicts.pop(key, None)
        told = {"ok": False, "output": self.calls.refusal(key) or REFUSED, "truncated": False}
        shown, self.announced = key in self.announced, self.announced - {key}
        return [event("result", self._agent(key[0]), call=key[1], **told)] if shown else []

    # A running part with no input releases nothing to judge: refused, never raised.
    def _release(self, key: Key) -> list:
        waiting = [request for request, props in self.held.items() if _call(props) == key]
        if key not in self.inputs:
            return [item for request in waiting for item in self.expire(request)]
        return [item for request in waiting for item in self._build(self.held.pop(request))]

    def _permission_asked(self, props: Mapping) -> list:
        session, request = it.as_text(props.get("sessionID")), it.as_text(props.get("id"))
        if not self._ours(session) or not request:
            return []
        if self.aborting:
            return self._refuse(props, it.BY_INTERRUPT, "interrupted", "interrupt")
        permission = it.as_text(props.get("permission"))
        if permission == "external_directory":
            return [it.Reply(request, "once")]
        if permission == "doom_loop":
            metadata = mapping(props.get("metadata"))
            return [self._request(props, "doom_loop", metadata, (Tool("doom_loop"),))]
        key = _call(props)
        if not key[1] or key not in self.seen:
            return [
                it.Reply(request, "reject", it.NO_TOOL),
                it.error(it.NO_TOOL, self._agent(session)),
            ]
        self.calls.ask(key)
        if key not in self.inputs:
            self.held[request] = props
            return [it.Held(request)]
        return self._build(props)

    def _build(self, props: Mapping) -> list:
        key = _call(props)
        tool, args = self.inputs[key]
        patterns = [p for p in props.get("patterns") or [] if isinstance(p, str)]
        found = oa.actions(tool, args, self.layout.root, patterns, layout=self.layout)
        if isinstance(found, oa.Refused):
            return self._refuse(props, found.message, "refused", "policy")
        return [self._request(props, tool, args, found)]

    def _request(self, props: Mapping, tool: str, args: Mapping, actions: tuple) -> Item:
        request, session = it.as_text(props.get("id")), it.as_text(props.get("sessionID"))
        key = _call(props)
        self.pending[request] = key
        call = key[1] or None
        return ApprovalRequest(request, call, self._agent(session), tool, args, actions[0], actions)

    def _refuse(self, props: Mapping, message: str, reason: str, by: str) -> list:
        request, session = it.as_text(props.get("id")), it.as_text(props.get("sessionID"))
        key = _call(props)
        self.calls.decline(key, message)
        self.rejected.add(key)
        tool, args = self.inputs.get(key, (it.as_text(props.get("permission")), {}))
        named = it.subject(tool, args, self.layout.root)
        refused = it.refusal(self._agent(session), key[1] or None, named, reason, message, by)
        return [it.Reply(request, "reject", message), refused]

    def expire(self, request: str) -> list:
        """A held request whose input did not arrive in time: refused."""
        props = self.held.pop(request, None)
        if props is None:
            return []
        self.calls.decline(_call(props), it.NO_INPUT)
        self.rejected.add(_call(props))
        agent = self._agent(it.as_text(props.get("sessionID")))
        return [it.Reply(request, "reject", it.NO_INPUT), it.error(it.NO_INPUT, agent)]

    def take(self, request: str, allow: bool, message: str = "") -> str | None:
        """The request to answer, once; records the verdict."""
        key = self.pending.pop(request, None)
        if key is None:
            return None
        self.calls.answer(key, allow, message)
        if not allow:
            self.rejected.add(key)
        return request

    def interrupted(self) -> list:
        """Every waiting request refused, and new ones until the turn ends."""
        found: list = []
        for request, key in list(self.pending.items()):
            self.take(request, False, it.BY_INTERRUPT)
            found += [it.Reply(request, "reject", it.BY_INTERRUPT), Withdrawn(request, "interrupt")]
            # OpenCode fails an aborted call only after the idle, too late for
            # the page: its result is sent now, and its failure says nothing.
            found += self._refused(key)
            self.rejected.add(key)
        for props in list(self.held.values()):
            self.held.pop(it.as_text(props.get("id")))
            found += self._refuse(props, it.BY_INTERRUPT, "interrupted", "interrupt")
        self.aborting = self.running
        return found

    def _question_asked(self, props: Mapping) -> list:
        session, request = it.as_text(props.get("sessionID")), it.as_text(props.get("id"))
        if not self._ours(session) or not request:
            return []
        refused = it.refusal(
            self._agent(session), None, "question", "unsupported", it.QUESTION, "policy"
        )
        return [it.RejectQuestion(request), refused]

    def _session_error(self, props: Mapping) -> list:
        session = it.as_text(props.get("sessionID"))
        error = mapping(props.get("error"))
        if not self._ours(session) or error.get("name") == it.ABORTED:
            return []
        said = it.as_text(mapping(error.get("data")).get("message"))
        said = said or it.as_text(error.get("name")) or "no reason given"
        self.failed = self.failed or session == self.session_id
        return [it.error(f"OpenCode reported an error: {said}", self._agent(session))]

    def _session_idle(self, props: Mapping) -> list:
        session = it.as_text(props.get("sessionID"))
        self.calls.end_turn(session)
        self.seen = {key for key in self.seen if key[0] != session}
        self.announced = {key for key in self.announced if key[0] != session}
        if session != self.session_id or not self.running:
            return []
        stop = "interrupted" if self.aborting else "error" if self.failed else "done"
        self.running = self.aborting = self.failed = False
        return [self.turn_end(stop)]

    def turn_end(self, stop: str) -> dict:
        return event("turn_end", None, stop=stop, session_id=self.session_id, resume=None)

    def lost(self, stop: str) -> list[Item]:
        """What a server that ended leaves: its requests withdrawn, and a
        running turn ended with `stop`."""
        found: list[Item] = [Withdrawn(request, "closed") for request in self.pending]
        for table in (self.pending, self.held, self.inputs):
            table.clear()
        self.calls.forget()
        self.rejected.clear()
        self.aborting = self.failed = False
        if self.running:
            self.running = False
            found.append(self.turn_end(stop))
        return found


_PARTS = ("message.updated", "message.part.delta", "message.part.updated")
_SESSIONS = ("session.created", "session.error", "session.idle")
HANDLED = frozenset((*_PARTS, *_SESSIONS, "permission.asked", "question.asked"))


def _call(props: Mapping) -> Key:
    call = mapping(props.get("tool")).get("callID")
    return it.as_text(props.get("sessionID")), it.as_text(call)
