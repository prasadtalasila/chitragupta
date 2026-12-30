"""What `dossier status` and `gate` print under `--json`. Read-only."""

import asyncio
from pathlib import Path

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.citation_gate import build_gate
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._status import NOT_YET_PRINTED, build_dossier_status
from chitragupta.core.draft.spec._pipeline import book_tex
from chitragupta.core.policy.scope import READ
from chitragupta.core.refusals import Conflict
from chitragupta.core.results import printed
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._paths import MAX_PATH, confined, refused
from chitragupta.webapp._routes import hand_reads
from chitragupta.webapp._routes.hand_reads import HandRoute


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
    # --all re-runs every dossier's queries, so it runs in a spare process and no quick read waits
    # behind it.
    if all_dossiers:
        payload = await _undropped(request, kwargs)
    else:
        payload = await _executor.call(request, build_dossier_status, **kwargs)
    return JSONResponse(printed(payload, NOT_YET_PRINTED))


Maybe = Annotated[str | None, Query(min_length=1, max_length=MAX_PATH)]


# No CHITRAGUPTA_GATE_CALLER is set here, so the gate's liveness check records nothing. The route
# takes the book and gates the file the pipeline's Assemble stop reads.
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


BOOK_TEX = "Gates the book.tex in the book's rendered mirror; the CLI names that file instead."

# By hand: the status read has two lanes and asks again when dropped, and the gate takes a draft or
# a book, never both.
ROUTES = (
    HandRoute("/api/draft/dossier/status", dossier_status, build_dossier_status),
    HandRoute(
        "/api/draft/gate",
        gate,
        build_gate,
        renamed={"draft": "paths"},
        only={"book": BOOK_TEX},
        single=("draft",),
        optional=("draft",),
    ),
)


def add(app: FastAPI) -> None:
    hand_reads.add(app, ROUTES)
