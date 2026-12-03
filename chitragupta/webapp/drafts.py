"""`GET /api/draft/dossier/list`: `dossier list --json`'s payload, which
the draft selector lists. Read-only."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.dossier import build_dossier_list
from chitragupta.core.policy.scope import READ
from chitragupta.webapp import _executor


async def list_dossiers(request: Request) -> JSONResponse:
    return JSONResponse(await _executor.call(request, build_dossier_list, write_scope=READ))


def add(app: FastAPI) -> None:
    app.add_api_route(
        "/api/draft/dossier/list", list_dossiers, methods=["GET"], response_model=None
    )
