"""The actions a person runs on selected text, which belong to the project and not to a draft."""

from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import StringConstraints

from chitragupta.core.draft.actions import (
    build_actions_delete,
    build_actions_list,
    build_actions_save,
)
from chitragupta.core.policy import scope
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import refused
from chitragupta.webapp._routes._writes import Body

# Loose bounds only: the core refuses a name or an instruction that is too long, as the CLI does.
ActionName = Annotated[str, StringConstraints(min_length=1, max_length=2000)]
ActionInstruction = Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class SaveActionBody(Body):
    name: ActionName
    instruction: ActionInstruction


class DeleteActionBody(Body):
    name: ActionName


async def listed(request: Request) -> JSONResponse:
    refusal = refused(request, ())
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, build_actions_list, write_scope=scope.READ))


async def save(request: Request, body: SaveActionBody) -> JSONResponse:
    found = await _executor.call(
        request,
        build_actions_save,
        body.name,
        instruction=body.instruction,
        write_scope=scope.UNRESTRICTED,
    )
    return JSONResponse(found)


async def delete(request: Request, body: DeleteActionBody) -> JSONResponse:
    found = await _executor.call(
        request, build_actions_delete, body.name, write_scope=scope.UNRESTRICTED
    )
    return JSONResponse(found)


def add(app: FastAPI) -> None:
    app.add_api_route("/api/draft/actions/list", listed, methods=["GET"], response_model=None)
    for name, route in (("save", save), ("delete", delete)):
        app.add_api_route(
            f"/api/draft/actions/{name}", route, methods=["POST"], response_model=None
        )
