"""`GET /api/corpus/ledger` and `GET /api/draft/retrieve/search`: the
ledger and the BM25 search, read-only, each answering what the CLI's
`--json` prints for the same arguments.

The search route never accepts `log`, `unit`, `y_prev` or `origin`: `log`
writes a dossier, and without them the only write is the named cache,
`retrieval_index.json`."""

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.corpus.ledger_view import build_ledger
from chitragupta.core.draft.retrieve import build_retrieve_search
from chitragupta.webapp import _executor

MAX_TEXT = 512
MAX_K = 10_000
MAX_CHARS = 2_000

Text = Annotated[str | None, Query(max_length=MAX_TEXT)]


async def read_ledger(
    request: Request,
    list_all: Annotated[bool, Query(alias="list")] = False,
    status: Text = None,
    collection: Text = None,
    citekey: Text = None,
    collections: bool = False,
) -> JSONResponse:
    payload = await _executor.call(
        request,
        build_ledger,
        citekey=citekey,
        status=status,
        collection=collection,
        list_all=list_all,
        collections=collections,
    )
    return JSONResponse(payload)


async def search(
    request: Request,
    q: Annotated[str, Query(min_length=1, max_length=MAX_TEXT)],
    k: Annotated[int, Query(ge=1, le=MAX_K)] = 5,
    chars: Annotated[int, Query(ge=1, le=MAX_CHARS)] = 500,
    collection: Text = None,
) -> JSONResponse:
    payload = await _executor.call(
        request, build_retrieve_search, q, k=k, chars=chars, collection=collection
    )
    return JSONResponse(payload)


def add(app: FastAPI) -> None:
    app.add_api_route("/api/corpus/ledger", read_ledger, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/retrieve/search", search, methods=["GET"], response_model=None)
