"""`GET /api/draft/dossier/list`, `/api/draft/dossier/status`,
`/api/draft/dossier/outline` and `/api/draft/gate`: what `dossier list`,
`dossier status`, `dossier outline` and `gate` print under `--json`, for
the draft selector, the landing, the draft's steps and the book's Assemble
stop. Read-only."""

import asyncio
from pathlib import Path

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.citation_gate import build_gate
from chitragupta.core.draft.dossier import build_dossier_list, draft_relpath
from chitragupta.core.draft.dossier._outline import build_dossier_outline
from chitragupta.core.draft.dossier._status import NOT_YET_PRINTED, build_dossier_status
from chitragupta.core.draft.spec._pipeline import book_tex
from chitragupta.core.policy.scope import READ
from chitragupta.core.refusals import Conflict
from chitragupta.core.results import printed
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._paths import MAX_PATH, confined, refused


async def list_dossiers(request: Request) -> JSONResponse:
    return JSONResponse(await _executor.call(request, build_dossier_list, write_scope=READ))


DROPPED_WAIT = 0.5


# A page reloaded while its drift read runs asks again at once: it waits for
# that run to end and asks after it, where a person's slow verb is dropped.
async def _undropped(request: Request, kwargs: dict) -> dict:
    while True:
        try:
            return await _spare.call(request, "read", build_dossier_status, **kwargs)
        except _spare.Dropped:
            if await request.is_disconnected():
                raise Conflict(_spare.LEFT) from None
            await asyncio.sleep(DROPPED_WAIT)


async def dossier_status(
    request: Request,
    all_dossiers: Annotated[bool, Query(alias="all")] = False,
    draft: Annotated[str | None, Query(min_length=1, max_length=MAX_PATH)] = None,
    steps: bool = False,
) -> JSONResponse:
    kwargs = {
        "draft": None if draft is None else confined(draft, "draft"),
        "all_dossiers": all_dossiers,
        "steps": steps,
        "as_json": True,
        "write_scope": READ,
    }
    # --all re-runs every dossier's queries, seconds on a real project, so
    # it runs in a spare process and no quick read waits behind it (#1467).
    if all_dossiers:
        payload = await _undropped(request, kwargs)
    else:
        payload = await _executor.call(request, build_dossier_status, **kwargs)
    return JSONResponse(printed(payload, NOT_YET_PRINTED))


Draft = Annotated[str, Query(min_length=1, max_length=MAX_PATH)]


async def dossier_outline(request: Request, draft: Draft, check: bool = False) -> JSONResponse:
    refusal = refused(request, ("draft", "check"), draft=draft)
    if refusal:
        return refusal
    payload = await _executor.call(
        request, build_dossier_outline, confined(draft, "draft"), check=check, write_scope=READ
    )
    return JSONResponse(payload)


Maybe = Annotated[str | None, Query(min_length=1, max_length=MAX_PATH)]


# No CHITRAGUPTA_GATE_CALLER is set here, so the gate's liveness check records nothing.
# A book's `book.tex` is in its rendered mirror, so the route takes the book
# and gates the file the pipeline's Assemble stop reads.
async def gate(request: Request, draft: Maybe = None, book: Maybe = None) -> JSONResponse:
    if (draft is None) == (book is None):
        return JSONResponse({"detail": "Give exactly one of `draft` and `book`."}, status_code=422)
    refusal = refused(request, ("draft", "book"), draft=draft, book=book)
    if refusal:
        return refusal
    if book is None:
        path = confined(draft, "draft")
    else:
        path = confined(draft_relpath(book_tex(Path(confined(book, "book")))), "book")
    payload = await _executor.call(request, build_gate, [path], write_scope=READ)
    return JSONResponse(payload)


def add(app: FastAPI) -> None:
    for path, endpoint in (
        ("/api/draft/dossier/list", list_dossiers),
        ("/api/draft/dossier/status", dossier_status),
        ("/api/draft/dossier/outline", dossier_outline),
        ("/api/draft/gate", gate),
    ):
        app.add_api_route(path, endpoint, methods=["GET"], response_model=None)
