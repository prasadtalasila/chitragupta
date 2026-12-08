"""`GET /api/corpus/ledger` and `GET /api/draft/retrieve/search`: the
ledger and the BM25 search, read-only, each answering what the CLI's
`--json` prints for the same arguments.

The search route never accepts `log`, `y_prev` or `origin`: `log` writes a
dossier, and without them its only writes are the two named caches,
`retrieval_index.json` and, for `unit=passage`, `retrieval_passage_index.json`."""

from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.corpus.ledger_find import DEFAULT_LIMIT
from chitragupta.core.corpus.ledger_view import build_ledger
from chitragupta.core.draft.retrieve import build_retrieve_search
from chitragupta.core.policy.scope import READ
from chitragupta.webapp import _executor

MAX_TEXT = 512
MAX_K = 10_000
MAX_CHARS = 2_000
MAX_LIMIT = 50

Text = Annotated[str | None, Query(max_length=MAX_TEXT)]
Words = Annotated[str | None, Query(min_length=1, max_length=MAX_TEXT)]
Field = Literal["all", "citekey", "author", "title"]
Sort = Literal["match", "citekey", "title", "authors", "year", "status"]
Unit = Literal["document", "passage"]


async def read_ledger(  # pylint: disable=too-many-arguments
    request: Request,
    list_all: Annotated[bool, Query(alias="list")] = False,
    status: Text = None,
    collection: Text = None,
    citekey: Text = None,
    collections: bool = False,
    find: Words = None,
    field: Annotated[Field, Query(alias="in")] = "all",
    author: Words = None,
    sort: Sort | None = None,
    desc: bool = False,
    grouped: bool = False,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
) -> JSONResponse:
    payload = await _executor.call(
        request,
        build_ledger,
        citekey=citekey,
        status=status,
        collection=collection,
        list_all=list_all,
        collections=collections,
        find=find,
        field=field,
        author=author,
        sort=sort,
        desc=desc,
        grouped=grouped,
        limit=limit,
        write_scope=READ,
    )
    return JSONResponse(payload)


async def search(
    request: Request,
    q: Annotated[str, Query(min_length=1, max_length=MAX_TEXT)],
    k: Annotated[int, Query(ge=1, le=MAX_K)] = 5,
    chars: Annotated[int, Query(ge=1, le=MAX_CHARS)] = 500,
    unit: Unit = "document",
    collection: Text = None,
) -> JSONResponse:
    payload = await _executor.call(
        request,
        build_retrieve_search,
        q,
        k=k,
        chars=chars,
        unit=unit,
        collection=collection,
        write_scope=READ,
    )
    return JSONResponse(payload)


def add(app: FastAPI) -> None:
    app.add_api_route("/api/corpus/ledger", read_ledger, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/retrieve/search", search, methods=["GET"], response_model=None)
