"""Plain ASGI around the whole app, so no route can skip a check.

Not BaseHTTPMiddleware, which mishandles streamed responses.
"""

import json
import logging
import secrets
from collections.abc import Awaitable, Callable

from chitragupta.core import refusals
from chitragupta.core.results import RefusalBody, RouteRefusal
from chitragupta.webapp._guards import Refusal, header_map, is_api, run_checks

log = logging.getLogger(__name__)

# The page's paths: each load gets a fresh style nonce, in the policy and in the
# page's <meta name="csp-nonce">. Never 'unsafe-inline'.
PAGES = ("/", "/index.html")
NONCE = "chitragupta.csp_nonce"


def policy(nonce: str | None = None) -> str:
    style = f"style-src 'self' 'nonce-{nonce}'" if nonce else "style-src 'self'"
    return (
        f"default-src 'self'; script-src 'self'; {style}; connect-src 'self'; "
        "img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    )


CSP = policy()
OTHER_HEADERS: tuple[tuple[bytes, bytes], ...] = (
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
)
NO_STORE = (b"cache-control", b"no-store")
POLICY_VIOLATION = 1008


def _headers_for(path: str, existing: list, nonce: str | None = None) -> list:
    # Ours replace any the app set, so a route cannot weaken them.
    ours = [(b"content-security-policy", policy(nonce).encode("latin-1")), *OTHER_HEADERS]
    if is_api(path) or nonce:
        ours.append(NO_STORE)
    names = {name for name, _ in ours}
    return [h for h in existing if h[0].lower() not in names] + ours


def _document(said: str) -> bytes:
    core = refusals.Refusal
    body = RefusalBody(reason=core.REASON, message=said, exit_code=core.exit_code)
    return json.dumps(RouteRefusal(refusal=body)).encode("utf-8")


class GuardMiddleware:
    def __init__(self, app, *, port: int, token: str) -> None:
        self.app = app
        self.port = port
        self.token = token

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": POLICY_VIOLATION})
            return
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = header_map(scope["headers"])
        refusal = run_checks(scope["method"], scope["path"], headers, self.port, self.token)
        if refusal:
            await self._refuse(scope["path"], refusal, send)
            return
        nonce = secrets.token_urlsafe(16) if scope["path"] in PAGES else None
        if nonce:
            scope = {**scope, NONCE: nonce}
        await self.app(scope, receive, self._wrap(scope["path"], send, nonce))

    @staticmethod
    async def _refuse(path: str, refusal: Refusal, send) -> None:
        log.debug("refused %s: %s %s", path, refusal.status, refusal.reason)
        body, own = b"", []
        if refusal.said:
            body, own = _document(refusal.said), [(b"content-type", b"application/json")]
        length = (b"content-length", str(len(body)).encode("latin-1"))
        headers = _headers_for(path, [length, *own])
        await send({"type": "http.response.start", "status": refusal.status, "headers": headers})
        await send({"type": "http.response.body", "body": body})

    @staticmethod
    def _wrap(path: str, send, nonce: str | None) -> Callable[[dict], Awaitable[None]]:
        async def guarded_send(message) -> None:
            if message["type"] == "http.response.start":
                headers = _headers_for(path, list(message["headers"]), nonce)
                message = {**message, "headers": headers}
            await send(message)

        return guarded_send
