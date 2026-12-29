"""The interface every harness's adapter implements, and what it yields besides events."""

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
class Unprompted:
    """The harness began a turn of its own, as Claude Code does when a subagent ends."""


@dataclass(frozen=True)
class Echoed:
    """The harness has read the prompt: what the agent said before was no answer to it."""


@dataclass(frozen=True)
class Reported:
    # The model the main agent says it runs.
    model: str


Item = AgentEvent | ApprovalRequest | Withdrawn | Background | Unprompted | Echoed | Reported


def mapping(value: object) -> Mapping:
    return value if isinstance(value, Mapping) else {}


def text_or_empty(value: object) -> str:
    return value if isinstance(value, str) else ""


def event(kind: str, agent: str | None, **fields: object) -> dict:
    return {"kind": kind, "seq": 0, "agent": agent, **fields}


class Adapter(Protocol):
    harness: Harness

    @property
    def note(self) -> str | None:
        """`None` once the harness is ready, when the adapter yields a `session` event."""

    @property
    def session_id(self) -> str | None:
        """The harness's conversation id, once it is known."""

    @property
    def resume(self) -> str | None:
        """The terminal command that resumes the conversation, once it has an id."""

    @property
    def environment(self) -> Mapping[str, str]:
        """Where the harness's session log is found."""

    async def start(self, resume: str | None = None) -> None:
        """Starts the process, resuming conversation `resume` when given."""

    async def models(self) -> list[ModelOption]:
        """The models the harness offers, once it says; none when it does not."""

    async def choose(self, choice: Choice) -> None:
        """Applies from the conversation's first prompt."""

    async def send(self, text: str) -> None:
        """First restarts a process that exited."""

    def messages(self) -> AsyncIterator[Item]:
        """Every item from every process this adapter starts, until `stop`. A `Withdrawn` request
        must not be answered. An empty `Background` follows the end of the running subagents.
        """

    async def answer(self, request: ApprovalRequest, allow: bool, message: str = "") -> None:
        """A withdrawn request is ignored."""

    async def interrupt(self) -> None:
        """Stops the current turn."""

    async def stop(self) -> None:
        """Ends `messages` once the process is gone."""

    def kill(self) -> None:
        """Must work with no event loop."""
