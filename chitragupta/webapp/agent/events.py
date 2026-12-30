"""What the agent stream carries: one `TypedDict` per kind, and the SSE encoder. The schema
generator reads `AgentEvent`, so this module imports nothing of the webapp's dependencies.
"""

import json
from typing import Literal, NotRequired, TypedDict

from chitragupta.core.draft.citation_gate import GateFile
from chitragupta.core.draft.query._passages import Mode, PassageRef
from chitragupta.core.draft.query._summary import SummaryCheck
from chitragupta.core.policy.cards import Answer, Reason
from chitragupta.core.review.feedback import FeedbackComment, FeedbackPlace, FeedbackRun
from chitragupta.core.review.feedback.rewrite import Rewritten

Harness = Literal["claude", "codex", "opencode"]


class Binding(TypedDict):
    draft: str
    # No snapshot, so no rollback: the draft did not exist when bound.
    new: bool
    snapshot: str | None
    gate: Literal["pass", "fail", "unchecked"]


class SessionEvent(TypedDict):
    kind: Literal["session"]
    seq: int
    agent: str | None
    session_id: str | None
    harness: Harness
    scope: str
    state: Literal["starting", "idle", "running", "stopped"]
    resumed: bool
    # The terminal command that resumes this conversation, once it has an id.
    resume: str | None
    binding: Binding | None
    # A subagent runs past its parent's turn, so Stop still has something to end.
    background: bool
    # While `starting`, what the page shows.
    note: NotRequired[str]


class ModelOption(TypedDict):
    id: str
    name: str
    # The model `id` stands for, when the agent says which.
    resolved: str | None
    efforts: list[str]


class Choice(TypedDict):
    model: str | None
    effort: str | None


NO_CHOICE: Choice = {"model": None, "effort": None}


class ModelsEvent(TypedDict):
    kind: Literal["models"]
    seq: int
    agent: str | None
    options: list[ModelOption]
    choice: Choice
    # The conversation has begun, so the choice cannot change.
    fixed: bool
    # The model the agent last said it runs.
    running: str | None


class PromptEvent(TypedDict):
    kind: Literal["prompt"]
    seq: int
    agent: str | None
    text: str
    turn: int


class TextEvent(TypedDict):
    kind: Literal["text"]
    seq: int
    agent: str | None
    delta: str


class CommandEvent(TypedDict):
    kind: Literal["command"]
    seq: int
    agent: str | None
    call: str
    tool: str
    subject: str


class ApprovalEvent(TypedDict):
    kind: Literal["approval"]
    seq: int
    agent: str | None
    request: str
    call: str | None
    tool: str
    subject: str
    reason: Reason
    why: str
    card: str
    answers: list[Answer]
    draft: str | None
    bind: str | None
    last_lines: list[str]


class AnsweredEvent(TypedDict):
    kind: Literal["answered"]
    seq: int
    agent: str | None
    request: str
    verdict: Literal["allow", "deny"]


class ResultEvent(TypedDict):
    kind: Literal["result"]
    seq: int
    agent: str | None
    call: str
    ok: bool
    output: str
    truncated: bool


class RefusalEvent(TypedDict):
    kind: Literal["refusal"]
    seq: int
    agent: str | None
    call: str | None
    subject: str
    reason: str
    message: str
    by: Literal["policy", "person", "closed", "interrupt"]


class TurnEndEvent(TypedDict):
    kind: Literal["turn_end"]
    seq: int
    agent: str | None
    stop: Literal["done", "interrupted", "error"]
    session_id: str | None
    resume: str | None


class ErrorEvent(TypedDict):
    kind: Literal["error"]
    seq: int
    agent: str | None
    message: str
    fatal: bool


class GateOutcome(TypedDict):
    verdict: int
    ok: bool
    files: list[GateFile]
    problem: str | None
    notes: list[str]


Trigger = Literal["call", "poll", "bind", "rollback"]


class GateEvent(TypedDict):
    """The bound draft's gate. Each file's `path` is relative to the project
    root, with `/` between its parts, as `draft` is."""

    kind: Literal["gate"]
    seq: int
    agent: str | None
    draft: str
    trigger: Trigger
    call: str | None
    verdict: int
    ok: bool
    files: list[GateFile]
    problem: str | None
    notes: list[str]


class RollbackEvent(TypedDict):
    kind: Literal["rollback"]
    seq: int
    agent: str | None
    draft: str
    restored_from: str
    saved_as: str
    restored: list[str]
    left: list[str]


class FeedbackEvent(TypedDict):
    """An agent's comments on one section of `draft`, checked by the server."""

    kind: Literal["feedback"]
    seq: int
    agent: str | None
    draft: str
    section: str | None
    comments: list[FeedbackComment]
    run: FeedbackRun


class SummaryEvent(TypedDict):
    """A summary the page asked for. `text` and `check` come with `done`, `why` with `failed`."""

    kind: Literal["summary"]
    seq: int
    agent: str | None
    id: str
    state: Literal["writing", "done", "failed"]
    query: str
    mode: Mode
    collection: str | None
    given: list[PassageRef]
    text: str
    check: SummaryCheck | None
    why: str | None
    # The saved query it was filed in.
    saved: str | None


class RewriteThread(TypedDict):
    """The latest round of one rewrite the page asked for."""

    kind: Literal["rewrite"]
    agent: str | None
    id: str
    draft: str
    # What the authorship journal groups by.
    action: str
    label: str
    state: Literal["writing", "done", "failed"]
    # The line shown for this round.
    asked: str
    # The words selected, as the draft has them.
    selected: str
    # The whole sentences holding them.
    place: FeedbackPlace
    # With `done`, as `run` is.
    reply: Rewritten | None
    # How many kept papers were sent, and how many the draft has, for Add citation.
    kept: tuple[int, int] | None
    run: FeedbackRun | None
    # With `failed`.
    why: str | None


class ReadingEvent(TypedDict):
    """A read-through under way, or how it ended. `started` is when its first command was heard."""

    kind: Literal["reading"]
    seq: int
    agent: str | None
    id: str
    draft: str
    card: str
    started: str
    # `stopping`: cancelled, and the agent has not stopped yet.
    state: Literal["reading", "saving", "stopping", "done", "failed", "cancelled"]
    # With the last three: the line to show.
    says: str | None
    # The card's open findings once it saved some.
    open: int | None


class _RewriteHead(TypedDict):
    kind: Literal["rewrite"]
    seq: int
    agent: str | None


class RewriteEvent(_RewriteHead, RewriteThread):
    pass


class ClosedEvent(TypedDict):
    kind: Literal["closed"]
    seq: int
    agent: str | None
    why: Literal["superseded", "server_stopping"]


AgentEvent = (
    SessionEvent
    | ModelsEvent
    | PromptEvent
    | TextEvent
    | CommandEvent
    | ApprovalEvent
    | AnsweredEvent
    | ResultEvent
    | RefusalEvent
    | TurnEndEvent
    | ErrorEvent
    | GateEvent
    | RollbackEvent
    | FeedbackEvent
    | SummaryEvent
    | RewriteEvent
    | ReadingEvent
    | ClosedEvent
)


def encode(event: AgentEvent) -> bytes:
    # ASCII JSON is one `data:` line, and a lone surrogate still encodes.
    data = json.dumps(event, separators=(",", ":"))
    return f"id: {event['seq']}\nevent: {event['kind']}\ndata: {data}\n\n".encode("ascii")
