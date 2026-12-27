"""The Query page's routes. The page names a passage by reference and digest, and the core reads the
text again, so no passage text or summary ever comes from the browser.
"""

from datetime import date
from pathlib import Path
from typing import Annotated, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import Field, StringConstraints, model_validator

from chitragupta.core.draft.dossier._skeleton import outline_of
from chitragupta.core.draft.query import (
    QueryShowPayload,
    build_query_delete,
    build_query_list,
    build_query_run,
    build_query_show,
    papers_of,
)
from chitragupta.core.draft.query import _send as core_send
from chitragupta.core.draft.query import _store
from chitragupta.core.draft.query._collections import named
from chitragupta.core.draft.query._copy import copied
from chitragupta.core.draft.query._passages import Kind, Mode, PassageRef, resolve
from chitragupta.core.draft.query._run import DEFAULT_K
from chitragupta.core.draft.query._semantic import SemanticState, semantic_state
from chitragupta.core.draft.query._summary import (
    DEFAULT_WORDS,
    MAX_WORDS,
    MIN_WORDS,
    WordsRange,
    words_range,
)
from chitragupta.core.policy import scope
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined, refused
from chitragupta.webapp._routes._authored import CHANGED, Expect, fingerprint, refuse_held
from chitragupta.webapp._routes._reads import Text
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath
from chitragupta.webapp._routes.picks import MAX_PASSAGE
from chitragupta.webapp.agent.events import Choice
from chitragupta.webapp.agent.replies import SummaryAsked

MAX_REFS = 300
MAX_K = 50
MAX_ID = 64
JOB_RUNNING = (
    "A sync or enrich is running and needs the GPU, so semantic search waits for it to end. "
    "Keyword search works meanwhile."
)

Id = Annotated[str, StringConstraints(min_length=1, max_length=MAX_ID)]
Papers = Annotated[int, Field(ge=1, le=MAX_K)]


class Ref(Body):
    citekey: Text
    kind: Kind
    index: Annotated[int, Field(ge=0, le=MAX_PASSAGE)]
    digest: Expect


Refs = Annotated[tuple[Ref, ...], Field(max_length=MAX_REFS)]


class SaveQueryBody(Body):
    query: Text
    mode: Mode
    # A slug, as `corpus ledger --collections` lists it.
    collection: Text | None = None
    k: Papers
    refs: Refs
    id: Id | None = None
    tab: Id | None = None
    summary: Id | None = None


class CopyBody(Body):
    id: Id | None = None
    query: Text | None = None
    mode: Mode | None = None
    collection: Text | None = None
    refs: Refs | None = None
    tab: Id | None = None
    summary: Id | None = None

    @model_validator(mode="after")
    def _one_source(self) -> "CopyBody":
        page = (self.query, self.mode, self.refs)
        if (self.id is None) != all(value is not None for value in page) or (
            self.id is not None
            and any(value is not None for value in (*page, self.collection, self.summary))
        ):
            raise ValueError("Give an id, or all of query, mode and refs.")
        return self


class SummaryBody(Body):
    tab: Id
    query: Text
    mode: Mode
    collection: Text | None = None
    refs: Annotated[tuple[Ref, ...], Field(min_length=1, max_length=MAX_REFS)]
    # A saved query's id: the server files the summary there when it is written.
    saved: Id | None = None
    words: Annotated[int, Field(ge=MIN_WORDS, le=MAX_WORDS)] = DEFAULT_WORDS
    model: Annotated[str | None, Field(max_length=200)] = None
    effort: Annotated[str | None, Field(max_length=200)] = None


class DeleteBody(Body):
    id: Id


class SendBody(Body):
    query: Text
    refs: Refs
    draft: DraftPath
    heading: Text
    expect: Expect
    apply: bool


class QueryState(SemanticState):
    summary_words: WordsRange


class QueryCopied(TypedDict):
    text: str


class QuerySent(core_send.Sent):
    expect: str


def _refs(given: tuple[Ref, ...]) -> list[PassageRef]:
    return [
        PassageRef(citekey=ref.citekey, kind=ref.kind, index=ref.index, digest=ref.digest)
        for ref in given
    ]


def _save(body: SaveQueryBody, summary: _store.QuerySummary | None) -> QueryShowPayload:
    papers = papers_of(body.query, _refs(body.refs))
    held = _store.save(
        body.query,
        body.mode,
        body.k,
        papers,
        collection=body.collection,
        id=body.id,
        summary=summary,
    )
    return build_query_show(held["id"], write_scope=scope.READ)


def _copy(body: CopyBody, summary: _store.QuerySummary | None) -> QueryCopied:
    if body.id is not None:
        shown = build_query_show(body.id, copy=True, write_scope=scope.READ)
        return QueryCopied(text=shown["copied"])
    papers = papers_of(body.query, _refs(body.refs))  # type: ignore[arg-type]
    today = date.today().isoformat()
    text = copied(
        body.query,  # type: ignore[arg-type]
        body.mode,  # type: ignore[arg-type]
        today,
        papers,
        summary,
        named(body.collection),
    )
    return QueryCopied(text=text)


def _watched(draft: Path) -> str:
    return fingerprint([outline_of(draft), draft])


def _send(body: SendBody, draft: str) -> QuerySent:
    path = Path(draft)
    if _watched(path) != body.expect:
        raise Conflict(CHANGED)
    picks = [core_send.picked(passage) for passage in resolve(body.query, _refs(body.refs))]
    with scope.override(scope.UNRESTRICTED):
        sent = core_send.send(path, body.heading, body.query, picks, apply=body.apply)
    return QuerySent(**sent, expect=_watched(path))


def _held(request: Request, body: SaveQueryBody | CopyBody) -> _store.QuerySummary | None:
    """The server's own text of the summary the page names, or None while it is being written."""
    if body.summary is None:
        return None
    session = request.app.state.sessions.session(body.tab or "")
    return None if session.writing(body.summary) else session.summary(body.summary)


async def run(
    request: Request,
    q: Annotated[str, Query(min_length=1, max_length=MAX_PATH)],
    semantic: bool = False,
    collection: Annotated[str | None, Query(min_length=1, max_length=MAX_PATH)] = None,
    k: Annotated[int, Query(ge=1, le=MAX_K)] = DEFAULT_K,
) -> JSONResponse:
    refusal = refused(request, ("q", "semantic", "collection", "k"))
    if refusal:
        return refusal
    kwargs = {
        "query": q,
        "semantic": semantic,
        "collection": collection,
        "k": k,
        "write_scope": scope.READ,
    }
    # The models take seconds to load, so no quick call may wait behind them.
    if semantic:
        job = request.app.state.jobs.current
        if job is not None and job.state != "ended":
            raise Conflict(JOB_RUNNING)
        return JSONResponse(await request.app.state.searcher.run(request, kwargs))
    return JSONResponse(await _executor.call(request, build_query_run, **kwargs))


async def state(request: Request) -> JSONResponse:
    refusal = refused(request, ())
    if refusal:
        return refusal
    found = await _executor.call(request, semantic_state)
    return JSONResponse(QueryState(**found, summary_words=words_range()))


async def listed(
    request: Request, find: Annotated[str | None, Query(max_length=MAX_PATH)] = None
) -> JSONResponse:
    refusal = refused(request, ("find",))
    if refusal:
        return refusal
    found = await _executor.call(request, build_query_list, find or None, write_scope=scope.READ)
    return JSONResponse(found)


async def show(
    request: Request,
    id: Annotated[str, Query(min_length=1, max_length=MAX_ID)],  # pylint: disable=redefined-builtin
) -> JSONResponse:
    refusal = refused(request, ("id",))
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, build_query_show, id, write_scope=scope.READ))


async def save(request: Request, body: SaveQueryBody) -> JSONResponse:
    summary = _held(request, body)
    kept = await _executor.call(request, _save, body, summary)
    if body.summary is not None and summary is None:
        request.app.state.sessions.session(body.tab).file_under(body.summary, kept["id"])
    return JSONResponse(kept)


async def copy(request: Request, body: CopyBody) -> JSONResponse:
    return JSONResponse(await _executor.call(request, _copy, body, _held(request, body)))


async def summarise(request: Request, body: SummaryBody) -> JSONResponse:
    session = request.app.state.sessions.session(body.tab)
    shown = await _executor.call(request, resolve, body.query, _refs(body.refs))
    choice = Choice(model=body.model, effort=body.effort)
    asked = await session.summarise(
        body.query,
        body.mode,
        shown,
        choice,
        body.saved,
        collection=body.collection,
        words=body.words,
    )
    return JSONResponse(SummaryAsked(id=asked), status_code=202)


async def delete(request: Request, body: DeleteBody) -> JSONResponse:
    found = await _executor.call(
        request, build_query_delete, body.id, write_scope=scope.UNRESTRICTED
    )
    return JSONResponse(found)


async def send(request: Request, body: SendBody) -> JSONResponse:
    draft = confined(body.draft, "draft", DRAFTS)
    if body.apply:
        refuse_held(request, [body.draft])
    return JSONResponse(await _executor.call(request, _send, body, draft))


def add(app: FastAPI) -> None:
    for name, route in (("run", run), ("state", state), ("list", listed), ("show", show)):
        app.add_api_route(f"/api/draft/query/{name}", route, methods=["GET"], response_model=None)
    for name, route in (("save", save), ("copy", copy), ("delete", delete), ("send", send)):
        app.add_api_route(f"/api/draft/query/{name}", route, methods=["POST"], response_model=None)
    app.add_api_route("/api/agent/summary", summarise, methods=["POST"], response_model=None)
