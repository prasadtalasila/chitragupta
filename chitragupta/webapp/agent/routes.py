"""The agent's five routes. GuardMiddleware runs every check before them
(loopback, Host, Origin, token, body size); none lets the agent change its
scope file, and an answer must name a request this tab's session holds."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Annotated

from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from chitragupta.core.policy.cards import Answer
from chitragupta.webapp.agent import events
from chitragupta.webapp.agent.replies import ApprovalAnswered, PromptAccepted
from chitragupta.webapp.agent.session import Busy, CardMoved, NoRequest, NotOffered, Subscriber
from chitragupta.webapp.agent.sessions import NoSession, Sessions, Stopping

KEEPALIVE = 15.0
TAB = r"^[A-Za-z0-9-]{1,64}$"
# Passed to the harness as `--resume <id>`: a leading `-` would read as an option.
SESSION_ID = r"^[A-Za-z0-9][A-Za-z0-9-]{0,127}$"
KEEPALIVE_COMMENT = b": keepalive\n\n"


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tab: Annotated[str, Field(pattern=TAB)]


class SessionBody(_Body):
    resume: Annotated[str | None, Field(pattern=SESSION_ID)] = None


class PromptBody(_Body):
    text: Annotated[str, Field(min_length=1)]


class ApprovalBody(_Body):
    request: Annotated[str, Field(min_length=1, max_length=256)]
    answer: Answer


TabBody = _Body


def _refused(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status)


REFUSALS = {
    NoSession: (404, "this tab has no agent session; open one first"),
    Stopping: (503, "the server is stopping"),
    Busy: (409, "a turn is running; wait for it to end, or interrupt it"),
    NoRequest: (404, "no approval request of this session has that id"),
    NotOffered: (422, "that answer is not offered for this request"),
    CardMoved: (409, "what this sign-off records has changed; read the new card"),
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
        subscriber = await sessions.attach(body.tab, body.resume)
        return EventStream(
            stream(subscriber, keepalive), lambda: sessions.detached(body.tab, subscriber)
        )

    async def prompt(body: PromptBody) -> Response:
        turn = await sessions.session(body.tab).prompt(body.text)
        return JSONResponse(PromptAccepted(turn=turn), status_code=202)

    async def approval(body: ApprovalBody) -> Response:
        verdict = await sessions.session(body.tab).answer(body.request, body.answer)
        return JSONResponse(ApprovalAnswered(verdict=verdict))

    async def interrupt(body: TabBody) -> Response:
        await sessions.session(body.tab).interrupt()
        return Response(status_code=202)

    async def new(body: TabBody) -> Response:
        await sessions.session(body.tab).renew()
        return Response(status_code=202)

    for name, endpoint in [
        ("session", open_session),
        ("prompt", prompt),
        ("approval", approval),
        ("interrupt", interrupt),
        ("new", new),
    ]:
        app.add_api_route(f"/api/agent/{name}", endpoint, methods=["POST"], response_model=None)
    for error, (status, detail) in REFUSALS.items():
        app.add_exception_handler(error, _handler(status, detail))


def _handler(status: int, detail: str) -> Callable[..., Awaitable[JSONResponse]]:
    async def refuse(_request, _exc) -> JSONResponse:
        return _refused(status, detail)

    return refuse
