"""`GET /api/draft/dossier/list`, `/api/draft/dossier/status`,
`/api/draft/dossier/outline` and `/api/draft/gate`: what `dossier list`,
`dossier status`, `dossier outline` and `gate` print under `--json`, for
the draft selector, the landing and the draft's steps. Read-only."""

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.citation_gate import build_gate
from chitragupta.core.draft.dossier import build_dossier_list
from chitragupta.core.draft.dossier._outline import build_dossier_outline
from chitragupta.core.draft.dossier._status import NOT_YET_PRINTED, build_dossier_status
from chitragupta.core.policy.scope import READ
from chitragupta.core.results import printed
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import MAX_PATH, refused


async def list_dossiers(request: Request) -> JSONResponse:
    return JSONResponse(await _executor.call(request, build_dossier_list, write_scope=READ))


async def dossier_status(
    request: Request,
    all_dossiers: Annotated[bool, Query(alias="all")] = False,
    draft: Annotated[str | None, Query(min_length=1, max_length=MAX_PATH)] = None,
    steps: bool = False,
) -> JSONResponse:
    payload = await _executor.call(
        request,
        build_dossier_status,
        draft,
        all_dossiers=all_dossiers,
        steps=steps,
        as_json=True,
        write_scope=READ,
    )
    return JSONResponse(printed(payload, NOT_YET_PRINTED))


Draft = Annotated[str, Query(min_length=1, max_length=MAX_PATH)]


async def dossier_outline(request: Request, draft: Draft, check: bool = False) -> JSONResponse:
    refusal = refused(request, ("draft", "check"), draft=draft)
    if refusal:
        return refusal
    payload = await _executor.call(
        request, build_dossier_outline, draft, check=check, write_scope=READ
    )
    return JSONResponse(payload)


# No CHITRAGUPTA_GATE_CALLER is set here, so the gate's liveness check records nothing.
async def gate(request: Request, draft: Draft) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    payload = await _executor.call(request, build_gate, [draft], write_scope=READ)
    return JSONResponse(payload)


def add(app: FastAPI) -> None:
    for path, endpoint in (
        ("/api/draft/dossier/list", list_dossiers),
        ("/api/draft/dossier/status", dossier_status),
        ("/api/draft/dossier/outline", dossier_outline),
        ("/api/draft/gate", gate),
    ):
        app.add_api_route(path, endpoint, methods=["GET"], response_model=None)
