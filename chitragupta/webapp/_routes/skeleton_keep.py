"""Keeps the skeleton as the author edited it, before the page fills in the request to expand it,
since the expansion overwrites the draft file. Its `expect` covers the draft alone, so a second
click or a second tab is answered with the snapshot the first one took.
"""

from pathlib import Path
from typing import TypedDict

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.dossier._stage import save_edited
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, confined
from chitragupta.webapp._routes._authored import CHANGED, WRITING, Expect, fingerprint
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath


class SkeletonKept(TypedDict):
    draft: str
    snapshot: str


class KeepBody(Body):
    draft: DraftPath
    expect: Expect


def _keep(body: KeepBody, draft: str) -> SkeletonKept:
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {body.draft}")
    if fingerprint([path]) != body.expect:
        raise Conflict(CHANGED)
    return SkeletonKept(draft=body.draft, snapshot=save_edited(path, in_session=False).path.name)


async def keep(request: Request, body: KeepBody) -> JSONResponse:
    draft = confined(body.draft, "draft", DRAFTS)
    if any(session.running for session in request.app.state.sessions.bound_to(body.draft)):
        raise Conflict(WRITING)
    return JSONResponse(await _executor.call(request, _keep, body, draft))


def add(app: FastAPI) -> None:
    app.add_api_route(
        "/api/draft/dossier/skeleton/keep", keep, methods=["POST"], response_model=None
    )
