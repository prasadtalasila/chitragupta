"""The interface every harness's adapter implements, and what it yields
besides events."""

from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from chitragupta.core.policy.actions import Action
from chitragupta.webapp.agent.events import AgentEvent, Choice, Harness, ModelOption


@dataclass(frozen=True)
class ApprovalRequest:
    request: str
    call: str | None
    agent: str | None
    tool: str
    input: Mapping[str, object]
    action: Action
    # Every call the request makes, judged together by `decide_all`;
    # `action` is the first, and alone when this is empty.
    actions: tuple[Action, ...] = ()

    def __post_init__(self) -> None:
        if not self.actions:
            object.__setattr__(self, "actions", (self.action,))


@dataclass(frozen=True)
class Withdrawn:
    request: str
    # `interrupt`: the harness cancelled it; `closed`: lost with its process;
    # `policy`: the call changed while it waited, so the adapter refused it.
    by: Literal["interrupt", "closed", "policy"] = "interrupt"


@dataclass(frozen=True)
class Background:
    # The ids of the subagents running past their parent's turn; empty when none.
    tasks: tuple[str, ...]


@dataclass(frozen=True)
class Reported:
    # The model the main agent says it runs.
    model: str


Item = AgentEvent | ApprovalRequest | Withdrawn | Background | Reported


def mapping(value: object) -> Mapping:
    return value if isinstance(value, Mapping) else {}


def event(kind: str, agent: str | None, **fields: object) -> dict:
    return {"kind": kind, "seq": 0, "agent": agent, **fields}


class Adapter(Protocol):
    harness: Harness

    @property
    def note(self) -> str | None:
        """What the page shows while the harness starts; `None` once it is
        ready, when the adapter yields a `session` event."""

    @property
    def session_id(self) -> str | None:
        """The harness's conversation id, once it is known."""

    @property
    def resume(self) -> str | None:
        """The terminal command that resumes the conversation, once it has an id."""

    @property
    def environment(self) -> Mapping[str, str]:
        """The environment the harness runs in, where its session log is found."""

    async def start(self, resume: str | None = None) -> None:
        """Starts the process, resuming conversation `resume` when given."""

    async def models(self) -> list[ModelOption]:
        """The models the harness offers, once it says; none when it does not."""

    async def choose(self, choice: Choice) -> None:
        """Runs this conversation, from its first prompt, on `choice`."""

    async def send(self, text: str) -> None:
        """Writes one prompt, first restarting a process that exited."""

    def messages(self) -> AsyncIterator[Item]:
        """Every item from every process this adapter starts, until `stop`.
        A `Withdrawn` request was cancelled by the harness, or lost with its
        process, and must not be answered. A `Background` lists the
        subagents still running, and an empty one follows their end."""

    async def answer(self, request: ApprovalRequest, allow: bool, message: str = "") -> None:
        """Answers one pending request; a withdrawn one is ignored."""

    async def interrupt(self) -> None:
        """Stops the current turn."""

    async def stop(self) -> None:
        """Closes stdin, waits, terminates, kills; then ends `messages`."""

    def kill(self) -> None:
        """Kills the process at once, with no event loop needed."""
