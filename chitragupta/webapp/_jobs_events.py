"""The job runner's own events and state (#1271). Their kinds stay outside
both commands' JSON Lines unions, so a relayed line is never one of them."""

from typing import Literal, TypedDict

Verb = Literal["corpus sync", "enrich", "draft book assemble"]
Lane = Literal["sync", "assemble"]
State = Literal["running", "cancelling", "ended"]
Outcome = Literal["result", "refusal", "interrupted", "error", "stopped"]


class JobState(TypedDict):
    id: str
    verb: Verb
    subject: str | None
    command: str | None
    pid: int
    started_at: str
    ended_at: str | None
    state: State
    outcome: Outcome | None
    exit_code: int | None
    last_id: int
    stderr_tail: str | None


class JobEvent(TypedDict):
    kind: Literal["job"]
    job: JobState


class GapEvent(TypedDict):
    kind: Literal["gap"]
    missed: int


class OutputEvent(TypedDict):
    kind: Literal["output"]
    text: str


class ClosedEvent(TypedDict):
    kind: Literal["closed"]
    why: Literal["slow", "server_stopping"]


RunnerEvent = JobEvent | GapEvent | OutputEvent | ClosedEvent

RUNNER_KINDS = frozenset({"job", "gap", "output", "closed"})


class CurrentJob(TypedDict):
    job: JobState | None
