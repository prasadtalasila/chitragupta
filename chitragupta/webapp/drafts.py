"""`GET /api/draft/dossier/list` and `GET /api/draft/dossier/status`:
`dossier list --json`'s and `dossier status --json`'s documents, which
the draft selector and the landing screen read. Read-only."""

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.dossier import build_dossier_list
from chitragupta.core.draft.dossier._status import NOT_YET_PRINTED, build_dossier_status
from chitragupta.core.policy.scope import READ
from chitragupta.core.results import printed
from chitragupta.webapp import _executor

MAX_PATH = 512


async def list_dossiers(request: Request) -> JSONResponse:
    return JSONResponse(await _executor.call(request, build_dossier_list, write_scope=READ))


async def dossier_status(
    request: Request,
    all_dossiers: Annotated[bool, Query(alias="all")] = False,
    draft: Annotated[str | None, Query(min_length=1, max_length=MAX_PATH)] = None,
) -> JSONResponse:
    payload = await _executor.call(
        request,
        build_dossier_status,
        draft,
        all_dossiers=all_dossiers,
        as_json=True,
        write_scope=READ,
    )
    return JSONResponse(printed(payload, NOT_YET_PRINTED))


def add(app: FastAPI) -> None:
    app.add_api_route(
        "/api/draft/dossier/list", list_dossiers, methods=["GET"], response_model=None
    )
    app.add_api_route(
        "/api/draft/dossier/status", dossier_status, methods=["GET"], response_model=None
    )
