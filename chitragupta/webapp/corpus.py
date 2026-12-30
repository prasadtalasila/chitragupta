"""The ledger, read-only, answering what the CLI's `--json` prints."""

from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.corpus.ledger_find import DEFAULT_LIMIT
from chitragupta.core.corpus.ledger_view import build_ledger
from chitragupta.core.policy.scope import READ
from chitragupta.webapp import _executor
from chitragupta.webapp._routes import hand_reads
from chitragupta.webapp._routes.hand_reads import HandRoute

MAX_TEXT = 512
MAX_LIMIT = 50

Text = Annotated[str | None, Query(max_length=MAX_TEXT)]
Words = Annotated[str | None, Query(min_length=1, max_length=MAX_TEXT)]
Field = Literal["all", "citekey", "author", "title"]
Sort = Literal["match", "citekey", "title", "authors", "year", "status"]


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


# By hand: no model field can carry the key `in`, a Python keyword.
ROUTES = (HandRoute("/api/corpus/ledger", read_ledger, build_ledger, renamed={"in": "field"}),)


def add(app: FastAPI) -> None:
    hand_reads.add(app, ROUTES)
