"""`GET /api/paper`: one parsed paper's passages, read-only. The key is a
query parameter, never a path one, so the router cannot decode or split
it and `citekey_problem` stays its one validator."""

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.paper_passages import paper_passages
from chitragupta.webapp import _executor

MAX_CITEKEY = 512


async def read_paper(
    request: Request, citekey: Annotated[str, Query(min_length=1, max_length=MAX_CITEKEY)]
) -> JSONResponse:
    return JSONResponse(await _executor.call(request, paper_passages, citekey))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/paper", read_paper, methods=["GET"], response_model=None)
