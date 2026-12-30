"""How both servers answer a refusal, and an error the core can explain. The setup server imports
this, so nothing here may load the configuration.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from chitragupta.core.failures import explained
from chitragupta.core.refusals import Refusal
from chitragupta.core.results import RefusalBody, RouteRefusal, refusal_document


async def refused(_request: Request, exc: Refusal) -> JSONResponse:
    if exc.envelope is not None:
        return JSONResponse(refusal_document(exc), status_code=exc.http_status)
    body = RefusalBody(reason=exc.REASON, message=str(exc), exit_code=exc.exit_code)
    return JSONResponse(RouteRefusal(refusal=body), status_code=exc.http_status)


async def unusable(request: Request, exc: Exception) -> JSONResponse:
    known = explained(exc)
    if known is None:
        raise exc
    return await refused(request, known)


def install(app: FastAPI) -> None:
    app.add_exception_handler(Refusal, refused)
    app.add_exception_handler(OSError, unusable)
    app.add_exception_handler(UnicodeDecodeError, unusable)
