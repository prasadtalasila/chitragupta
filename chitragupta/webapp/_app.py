"""Routes never authenticate: GuardMiddleware wraps the whole app. Never add `Depends(...)` auth,
and keep every route under /api/ except the page's, which carries no data. The generated docs are
off because they would sit outside /api/ and so outside the token.
"""

import functools
from collections.abc import Callable
from typing import Any
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from chitragupta.core import config
from chitragupta.core.failures import explained
from chitragupta.core.printable import printable
from chitragupta.core.refusals import Refusal
from chitragupta.core.results import RefusalBody, RouteRefusal, refusal_document
from chitragupta.core.version import version
from chitragupta.webapp import (
    _executor,
    _routes,
    _searcher,
    _spare,
    book,
    corpus,
    drafts,
    paper,
    review,
)
from chitragupta.webapp._middleware import NONCE, PAGES, GuardMiddleware
from chitragupta.webapp._status import StatusPayload
from chitragupta.webapp.agent import routes
from chitragupta.webapp.agent.sessions import Sessions


NONCE_SLOT = "__CSP_NONCE__"


def status_payload() -> StatusPayload:
    return StatusPayload(
        project=config.PROJECT_ROOT.name,
        version=version(),
        min_passage_chars=config.WEBAPP_MIN_PASSAGE_CHARS,
    )


def _page(index: Path) -> Callable[[Request], HTMLResponse]:
    # Read per request: a rebuild changes its asset names while the server runs.
    def page(request: Request) -> HTMLResponse:
        html = index.read_text(encoding="utf-8")
        return HTMLResponse(html.replace(NONCE_SLOT, request.scope[NONCE]))

    return page


async def refused(_request: Request, exc: Refusal) -> JSONResponse:
    if exc.envelope is not None:
        return JSONResponse(refusal_document(exc), status_code=exc.http_status)
    body = RefusalBody(reason=exc.REASON, message=str(exc), exit_code=exc.exit_code)
    return JSONResponse(RouteRefusal(refusal=body), status_code=exc.http_status)


def _encodable(value: Any) -> Any:
    if isinstance(value, str):
        return printable(value)
    if isinstance(value, dict):
        return {printable(str(key)): _encodable(each) for key, each in value.items()}
    if isinstance(value, (list, tuple)):
        return [_encodable(each) for each in value]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return printable(str(value))


async def invalid(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's own 422 body, with every string made sendable: a lone surrogate in what a client
    sent would otherwise fail the encoding of the answer that names it.
    """
    return JSONResponse({"detail": _encodable(exc.errors())}, status_code=422)


async def unusable(request: Request, exc: Exception) -> JSONResponse:
    known = explained(exc)
    if known is None:
        raise exc
    return await refused(request, known)


def build_app(*, port: int, token: str, static_dir, sessions: Sessions) -> GuardMiddleware:
    app = FastAPI(
        docs_url=None, redoc_url=None, openapi_url=None, debug=False, lifespan=_executor.lifespan
    )
    app.state.core = _executor.new()
    app.state.spares = _spare.Spares(_routes.spare_modules())
    app.state.searcher = _searcher.Searcher()
    app.state.sessions = sessions
    sessions.run = functools.partial(_executor.submit, app.state.core)
    # Not include_router: FastAPI wraps it in one route the census cannot inspect. No response
    # model: FastAPI's would strip an undeclared key, not fail.
    app.add_api_route("/api/status", status_payload, methods=["GET"], response_model=None)
    routes.add(app, sessions)
    page = _page(Path(static_dir) / "index.html")
    for path in PAGES:
        app.add_route(path, page, methods=["GET"])
    paper.add(app)
    drafts.add(app)
    corpus.add(app)
    review.add(app)
    book.add(app)
    _routes.add(app)
    # A sync or enrich needs the GPU the models sit on.
    app.state.jobs.before = lambda lane: app.state.searcher.release() if lane == "sync" else None
    app.add_exception_handler(Refusal, refused)
    app.add_exception_handler(RequestValidationError, invalid)
    app.add_exception_handler(OSError, unusable)
    app.add_exception_handler(UnicodeDecodeError, unusable)
    app.mount("/", StaticFiles(directory=static_dir, html=True))
    return GuardMiddleware(app, port=port, token=token)
