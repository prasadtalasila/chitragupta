"""The style preferences a person's own choices propose, which belong to the project and not to a
draft.
"""

from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import StringConstraints

from chitragupta.core.draft.style.preferences import (
    build_preferences_accept,
    build_preferences_decline,
    build_preferences_list,
    build_preferences_remove,
)
from chitragupta.core.policy import scope
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import refused
from chitragupta.webapp._routes._writes import Body


class PreferenceBody(Body):
    id: Annotated[str, StringConstraints(min_length=1, max_length=200)]


async def listed(request: Request) -> JSONResponse:
    refusal = refused(request, ())
    if refusal:
        return refusal
    return JSONResponse(
        await _executor.call(request, build_preferences_list, write_scope=scope.READ)
    )


async def accept(request: Request, body: PreferenceBody) -> JSONResponse:
    found = await _executor.call(
        request, build_preferences_accept, body.id, write_scope=scope.UNRESTRICTED
    )
    return JSONResponse(found)


async def decline(request: Request, body: PreferenceBody) -> JSONResponse:
    found = await _executor.call(
        request, build_preferences_decline, body.id, write_scope=scope.UNRESTRICTED
    )
    return JSONResponse(found)


async def remove(request: Request, body: PreferenceBody) -> JSONResponse:
    found = await _executor.call(
        request, build_preferences_remove, body.id, write_scope=scope.UNRESTRICTED
    )
    return JSONResponse(found)


def add(app: FastAPI) -> None:
    app.add_api_route("/api/draft/preferences/list", listed, methods=["GET"], response_model=None)
    for name, route in (("accept", accept), ("decline", decline), ("remove", remove)):
        app.add_api_route(
            f"/api/draft/preferences/{name}", route, methods=["POST"], response_model=None
        )
