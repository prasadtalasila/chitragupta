"""Stop a check that waits or runs. Only a review write is claimed under its check's path, so a
read, a confirmation, the drain and a backup are never reached.
"""

from typing import Literal, TypedDict

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from chitragupta.core.report_kinds import AIDS
from chitragupta.webapp._routes._writes import DraftBody
from chitragupta.webapp._routes.review_reads import aid_draft

PATH = "/api/review/stop"


class StopBody(DraftBody):
    aid: Literal[tuple(AIDS)]  # type: ignore[valid-type]


class StopAnswer(TypedDict):
    # False when nothing of that check was waiting or running: it had already answered.
    stopped: bool


async def stop(request: Request, body: StopBody) -> JSONResponse:
    stopped = request.app.state.writing.stop(str(aid_draft(body)), f"/api/review/{body.aid}")
    return JSONResponse(StopAnswer(stopped=stopped))


def add(app: FastAPI) -> None:
    app.add_api_route(PATH, stop, methods=["POST"], response_model=None)
