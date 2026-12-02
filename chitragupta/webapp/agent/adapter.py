"""The interface every harness's adapter implements, and what it yields
besides events."""

from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from chitragupta.core.policy.decide import Action
from chitragupta.webapp.agent.events import AgentEvent, Harness


@dataclass(frozen=True)
class ApprovalRequest:
    request: str
    call: str | None
    agent: str | None
    tool: str
    input: Mapping[str, object]
    action: Action


@dataclass(frozen=True)
class Withdrawn:
    request: str
    # `interrupt`: the harness cancelled it; `closed`: lost with its process.
    by: Literal["interrupt", "closed"] = "interrupt"


@dataclass(frozen=True)
class Background:
    # The ids of the subagents running past their parent's turn; empty when none.
    tasks: tuple[str, ...]


Item = AgentEvent | ApprovalRequest | Withdrawn | Background


class Adapter(Protocol):
    harness: Harness

    @property
    def session_id(self) -> str | None:
        """The harness's conversation id, once it is known."""

    async def start(self, resume: str | None = None) -> None:
        """Starts the process, resuming conversation `resume` when given."""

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
