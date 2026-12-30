"""The agent's routes; GuardMiddleware runs every check before them. Only an answer or a choice the
page posts changes the scope file; an answer must name a request this tab's session holds.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Annotated

from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from chitragupta.core.policy import scope
from chitragupta.webapp.agent import events
from chitragupta.webapp.agent._session_kit import (
    Busy,
    Checking,
    CardMoved,
    ChoiceFixed,
    DraftBound,
    HandingOver,
    NoReading,
    NoRequest,
    NotListed,
    NotOffered,
    RewriteRuns,
    Saving,
    Starting,
    SummaryRuns,
    Subscriber,
    Working,
)
from chitragupta.webapp.agent.draft_binding import DraftHeld, NothingToRollBack
from chitragupta.webapp.agent.replies import ApprovalAnswered, PromptAccepted, ScopeChosen
from chitragupta.webapp.agent.sessions import NoSession, Sessions, Stopping

KEEPALIVE = 15.0
TAB = r"^[A-Za-z0-9-]{1,64}$"
# Passed to the harness as `--resume <id>`: a leading `-` would read as an option.
SESSION_ID = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$"
KEEPALIVE_COMMENT = b": keepalive\n\n"


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tab: Annotated[str, Field(pattern=TAB)]


class SessionBody(_Body):
    resume: Annotated[str | None, Field(pattern=SESSION_ID)] = None
    # The last event the page applied: the replay holds only later ones.
    after: Annotated[int, Field(ge=0)] = 0


class PromptBody(_Body):
    text: Annotated[str, Field(min_length=1)]
    model: Annotated[str | None, Field(max_length=200)] = None
    effort: Annotated[str | None, Field(max_length=200)] = None


class ApprovalBody(_Body):
    request: Annotated[str, Field(min_length=1, max_length=256)]
    answer: events.Answer


class ScopeBody(_Body):
    # Required, and null for No draft.
    draft: Annotated[str | None, Field(max_length=1024)]


class ReadingBody(_Body):
    id: Annotated[str, Field(max_length=64)]


TabBody = _Body


def _refused(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status)


BOUND = "This conversation is handed a draft. Take it back before you summarise."
SUMMARISING = (
    "The agent is summarising quoted passages, so no draft can be handed to it. "
    "Wait for the summary, or stop the turn."
)
REWRITING = "The agent is writing a rewrite. Wait for it, or stop the turn."
HANDING_OVER = "The draft is being handed over or taken back. Try again in a moment."

REFUSALS = {
    NoSession: (404, "this tab has no agent session; open one first"),
    Stopping: (503, "the server is stopping"),
    Busy: (409, "a turn is running; wait for it to end, or interrupt it"),
    Checking: (409, "The last answer is still being checked."),
    Starting: (409, "the agent is starting; wait until it is ready"),
    NoRequest: (404, "no approval request of this session has that id"),
    NoReading: (404, "That reading has ended."),
    Saving: (409, "The findings are being saved, which takes seconds."),
    NotOffered: (422, "that answer is not offered for this request"),
    NotListed: (422, "the agent does not offer that model or effort"),
    ChoiceFixed: (
        422,
        "the first message fixed the model and effort; start a new conversation to change them",
    ),
    CardMoved: (409, "what this sign-off records has changed; read the new card"),
    DraftBound: (409, BOUND),
    SummaryRuns: (409, SUMMARISING),
    RewriteRuns: (409, REWRITING),
    HandingOver: (409, HANDING_OVER),
    DraftHeld: (409, "This draft is open for writing in another tab"),
    Working: (
        409,
        "the agent is still working: wait until no turn runs, no card waits and no "
        "background subagent runs",
    ),
    NothingToRollBack: (
        409,
        "nothing to roll back: no draft is bound, or it did not exist when it was bound",
    ),
}


async def stream(subscriber: Subscriber, keepalive: float = KEEPALIVE) -> AsyncIterator[bytes]:
    while True:
        try:
            event = await asyncio.wait_for(subscriber.get(), keepalive)
        except TimeoutError:
            # A write to a dead connection is what ends this stream.
            yield KEEPALIVE_COMMENT
            continue
        if event is None:
            return
        yield events.encode(event)


class EventStream(StreamingResponse):
    media_type = "text/event-stream"

    def __init__(self, content: AsyncIterator[bytes], closed: Callable[[], None]) -> None:
        super().__init__(content)
        self._closed = closed

    async def __call__(self, scope, receive, send) -> None:
        # Here, not in the generator: a stream cancelled before its first event
        # never runs the generator's body, and the tab's grace timer must start.
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._closed()


def add(app: FastAPI, sessions: Sessions, keepalive: float = KEEPALIVE) -> None:
    async def open_session(body: SessionBody) -> Response:
        subscriber = await sessions.attach(body.tab, body.resume, body.after)
        return EventStream(
            stream(subscriber, keepalive), lambda: sessions.detached(body.tab, subscriber)
        )

    async def prompt(body: PromptBody) -> Response:
        choice: events.Choice = {"model": body.model, "effort": body.effort}
        turn = await sessions.session(body.tab).prompt(body.text, choice)
        return JSONResponse(PromptAccepted(turn=turn), status_code=202)

    async def approval(body: ApprovalBody) -> Response:
        verdict = await sessions.session(body.tab).answer(body.request, body.answer)
        return JSONResponse(ApprovalAnswered(verdict=verdict))

    async def interrupt(body: TabBody) -> Response:
        await sessions.session(body.tab).interrupt()
        return Response(status_code=202)

    async def cancel(body: ReadingBody) -> Response:
        await sessions.session(body.tab).cancel_reading(body.id)
        return Response(status_code=202)

    async def new(body: TabBody) -> Response:
        await sessions.session(body.tab).renew()
        return Response(status_code=202)

    async def choose(body: ScopeBody) -> Response:
        problem = None if body.draft is None else scope.draft_problem(body.draft)
        if problem:
            return _refused(422, problem)
        session = sessions.session(body.tab)
        await session.choose(body.draft)
        return JSONResponse(ScopeChosen(scope=session.scope_file.first))

    async def rollback(body: TabBody) -> Response:
        return JSONResponse(await sessions.session(body.tab).rollback())

    for name, endpoint in [
        ("session", open_session),
        ("prompt", prompt),
        ("approval", approval),
        ("interrupt", interrupt),
        ("reading/cancel", cancel),
        ("new", new),
        ("scope", choose),
        ("rollback", rollback),
    ]:
        app.add_api_route(f"/api/agent/{name}", endpoint, methods=["POST"], response_model=None)
    for error, (status, detail) in REFUSALS.items():
        app.add_exception_handler(error, _handler(status, detail))


def _handler(status: int, detail: str) -> Callable[..., Awaitable[JSONResponse]]:
    async def refuse(_request, _exc) -> JSONResponse:
        return _refused(status, detail)

    return refuse
