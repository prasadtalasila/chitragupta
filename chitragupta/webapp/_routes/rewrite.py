"""Asking the agent to rewrite selected words. The page names the words by their place in the saved
draft and a reply by its thread, so neither's text ever comes from the browser.
"""

from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import Field, StringConstraints, model_validator

from chitragupta.core.draft.actions import MAX_INSTRUCTION, RESERVED, action_of
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.refusals import Conflict
from chitragupta.core.review._claim_span import ClaimSpan
from chitragupta.core.review._handoff import read_draft
from chitragupta.core.review.feedback.rewrite_place import selected_at
from chitragupta.webapp import _executor
from chitragupta.webapp._routes._authored import Expect
from chitragupta.webapp._routes._reads import Text
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath
from chitragupta.webapp._routes.draft_text import MOVED
from chitragupta.webapp.agent._rewrite import MAX_THREADS
from chitragupta.webapp.agent._rewrite_rounds import NewRewrite, draft_at
from chitragupta.webapp.agent.events import Choice
from chitragupta.webapp.agent.replies import RewriteAsked, RewriteThreads
from chitragupta.webapp.agent.routes import TAB

Words = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_INSTRUCTION)
]
ThreadId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{16}$")]
Line = Annotated[int, Field(ge=1)]
Column = Annotated[int, Field(ge=0)]


class SpanBody(Body):
    from_line: Line
    from_col: Column
    to_line: Line
    to_col: Column


class _TabBody(Body):
    tab: Annotated[str, StringConstraints(pattern=TAB)]


class _AskBody(_TabBody):
    model: Annotated[str | None, Field(max_length=200)] = None
    effort: Annotated[str | None, Field(max_length=200)] = None

    @property
    def choice(self) -> Choice:
        return Choice(model=self.model, effort=self.effort)


class RewriteBody(_AskBody):
    draft: DraftPath
    expect: Expect
    span: SpanBody
    action: Text | None = None
    instruction: Words | None = None

    @model_validator(mode="after")
    def _one_request(self) -> "RewriteBody":
        if (self.action is None) == (self.instruction is None):
            raise ValueError("Give an action or an instruction.")
        return self


class RefineBody(_AskBody):
    id: ThreadId
    # Required, and null for another wording.
    words: Words | None


class ThreadsBody(_TabBody):
    ids: Annotated[tuple[ThreadId, ...], Field(max_length=MAX_THREADS)]


def _new(body: RewriteBody) -> NewRewrite:
    path = draft_at(body.draft)
    data, text = read_draft(path)
    if fingerprint([path], {path: data}) != body.expect:
        raise Conflict(MOVED)
    selected = selected_at(path, text, ClaimSpan(**body.span.model_dump()))
    if body.instruction is not None:
        line = " ".join(body.instruction.split())
        label = f'Own instruction, "{line}"'
        return NewRewrite(body.draft, RESERVED, label, "Rewrite", line, False, selected)
    row = action_of(body.action or "")
    group = row["id"] if row["built_in"] else RESERVED
    label, instruction = row["label"], row["instruction"]
    return NewRewrite(body.draft, group, label, label, instruction, group == "ground", selected)


async def ask(request: Request, body: RewriteBody) -> JSONResponse:
    session = request.app.state.sessions.session(body.tab)
    new = await _executor.call(request, _new, body)
    return JSONResponse(RewriteAsked(id=await session.rewrite(new, body.choice)), status_code=202)


async def refine(request: Request, body: RefineBody) -> JSONResponse:
    session = request.app.state.sessions.session(body.tab)
    held = await session.refine(body.id, body.words, body.choice)
    return JSONResponse(RewriteAsked(id=held), status_code=202)


async def state(request: Request, body: ThreadsBody) -> JSONResponse:
    session = request.app.state.sessions.session(body.tab)
    return JSONResponse(RewriteThreads(threads=session.threads(body.ids)))


async def forget(request: Request, body: ThreadsBody) -> Response:
    request.app.state.sessions.session(body.tab).forget(body.ids)
    return Response(status_code=202)


def add(app: FastAPI) -> None:
    for path, route in (("", ask), ("/refine", refine), ("/state", state), ("/forget", forget)):
        app.add_api_route(f"/api/agent/rewrite{path}", route, methods=["POST"], response_model=None)
