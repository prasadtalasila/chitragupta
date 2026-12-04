"""`GET /api/review/synthesis`: `review synthesis --json`'s document for a
draft, never filed: the route takes neither `write` nor `formats`."""

from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.policy.scope import READ
from chitragupta.core.review.synthesis import build_synthesis
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import MAX_PATH, confined, refused

DraftPath = Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
Unit = Literal["paragraph", "section", "document"]


async def synthesis(request: Request, draft: DraftPath, unit: Unit | None = None) -> JSONResponse:
    refusal = refused(request, ("draft", "unit"), draft=draft)
    if refusal:
        return refusal
    payload = await _executor.call(
        request, build_synthesis, Path(confined(draft, "draft")), unit=unit, write_scope=READ
    )
    return JSONResponse(payload)


def add(app: FastAPI) -> None:
    app.add_api_route("/api/review/synthesis", synthesis, methods=["GET"], response_model=None)
