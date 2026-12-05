"""`GET /api/paper`: one parsed paper's passages, and `GET
/api/draft/tldr/show` and `GET /api/draft/figures`: `tldr show --json`'s
and `figures --json`'s documents, which the explorer's detail pane
reads. Read-only. The key is a query parameter, never a path one, so the
router cannot decode or split it and `citekey_problem` stays its one
validator."""

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.draft_figures import build_figures
from chitragupta.core.draft.paper_passages import build_paper
from chitragupta.core.draft.tldr import NOT_YET_PRINTED, build_tldr_show
from chitragupta.core.policy import scope
from chitragupta.core.policy.scope import READ
from chitragupta.core.results import NOTES, printed
from chitragupta.webapp import _executor

MAX_CITEKEY = 512

Citekey = Annotated[str, Query(min_length=1, max_length=MAX_CITEKEY)]


# The reader's answer predates `draft paper`, and keeps its shape: the payload without the envelope.
ENVELOPE = ("verb", "command", "version", NOTES)


async def read_paper(request: Request, citekey: Citekey) -> JSONResponse:
    payload = await _executor.call(request, scope.run, READ, build_paper, citekey)
    return JSONResponse(printed(payload, ENVELOPE))


async def tldr_show(request: Request, citekey: Citekey) -> JSONResponse:
    payload = await _executor.call(request, build_tldr_show, citekey, write_scope=READ)
    return JSONResponse(printed(payload, NOT_YET_PRINTED))


async def figures(request: Request, citekey: Citekey) -> JSONResponse:
    return JSONResponse(await _executor.call(request, build_figures, citekey, write_scope=READ))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/paper", read_paper, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/tldr/show", tldr_show, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/figures", figures, methods=["GET"], response_model=None)
