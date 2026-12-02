"""Routes never authenticate: GuardMiddleware wraps the whole app.

Never add `Depends(...)` auth, and keep every route under /api/
(tests/webapp/test_webapp_app.py::test_route_census). The generated docs are
off because they would sit outside /api/ and so outside the token.
"""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from chitragupta.core import config
from chitragupta.core.version import installed_version
from chitragupta.webapp._middleware import GuardMiddleware
from chitragupta.webapp._status import StatusPayload
from chitragupta.webapp.agent import routes
from chitragupta.webapp.agent.sessions import Sessions


def status_payload() -> StatusPayload:
    return StatusPayload(project=config.PROJECT_ROOT.name, version=installed_version())


def build_app(*, port: int, token: str, static_dir, sessions: Sessions) -> GuardMiddleware:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, debug=False)
    # Not include_router: FastAPI wraps it in one route the census cannot inspect.
    # No response model: FastAPI's would strip an undeclared key, not fail (#1276 Q10).
    app.add_api_route("/api/status", status_payload, methods=["GET"], response_model=None)
    routes.add(app, sessions)
    app.mount("/", StaticFiles(directory=static_dir, html=True))
    return GuardMiddleware(app, port=port, token=token)
