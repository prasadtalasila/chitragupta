"""`GET /api/draft/spec/status`, `/api/draft/spec/show`,
`/api/draft/unit/status` and `/api/draft/book/status`: what `spec status`,
`spec show`, `unit status` and `book status` print under `--json`, for the
book screen. Read-only."""

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.book._status_command import build_book_status
from chitragupta.core.draft.spec._commands import build_spec_show, build_spec_status
from chitragupta.core.draft.unit._commands import build_unit_status
from chitragupta.core.policy.scope import READ
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import MAX_PATH, confined, refused

Book = Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
Maybe = Annotated[str | None, Query(min_length=1, max_length=MAX_PATH)]


async def spec_status(
    request: Request,
    book: Maybe = None,
    pipeline: bool = False,
    all_books: Annotated[bool, Query(alias="all")] = False,
) -> JSONResponse:
    refusal = refused(request, ("book", "pipeline", "all"), book=book)
    if refusal:
        return refusal
    payload = await _executor.call(
        request,
        build_spec_status,
        None if book is None else confined(book, "book"),
        pipeline=pipeline,
        all_books=all_books,
        write_scope=READ,
    )
    return JSONResponse(payload)


async def spec_show(
    request: Request, book: Book, unit: Maybe = None, text: bool = False
) -> JSONResponse:
    refusal = refused(request, ("book", "unit", "text"), book=book)
    if refusal:
        return refusal
    payload = await _executor.call(
        request, build_spec_show, confined(book, "book"), unit=unit, text=text, write_scope=READ
    )
    return JSONResponse(payload)


async def unit_status(request: Request, book: Book) -> JSONResponse:
    refusal = refused(request, ("book",), book=book)
    if refusal:
        return refusal
    payload = await _executor.call(
        request, build_unit_status, confined(book, "book"), write_scope=READ
    )
    return JSONResponse(payload)


async def book_status(request: Request, book: Book) -> JSONResponse:
    refusal = refused(request, ("book",), book=book)
    if refusal:
        return refusal
    payload = await _executor.call(
        request, build_book_status, confined(book, "book"), write_scope=READ
    )
    return JSONResponse(payload)


def add(app: FastAPI) -> None:
    for path, endpoint in (
        ("/api/draft/spec/status", spec_status),
        ("/api/draft/spec/show", spec_show),
        ("/api/draft/unit/status", unit_status),
        ("/api/draft/book/status", book_status),
    ):
        app.add_api_route(path, endpoint, methods=["GET"], response_model=None)
