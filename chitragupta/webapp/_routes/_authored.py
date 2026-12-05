"""Tier 4 (#1272): a person's write to what they authored or sign off. A
route runs only with the `expect` that `POST /api/confirm` gave for the
same body, checked again just before the builder, in the same call: on the
core executor, or for a slow verb in one process of `_spare.py`'s (#1420)."""

import functools
import hashlib
import importlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, TypedDict

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import StringConstraints, ValidationError, create_model

from chitragupta.core.draft.citation_gate import GatePayload, build_gate
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._rollback import take_webapp_snapshot
from chitragupta.core.policy.scope import READ, UNRESTRICTED
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor
from chitragupta.webapp._routes._reads import Text
from chitragupta.webapp._routes._writes import Body, WriteRoute, typed, written

CHANGED = "This changed after you confirmed it. Look again before you go on."
ABSENT = b"absent"

Expect = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Drafts = Callable[[dict[str, Any]], tuple[str, ...]]


def _none(_arguments: dict[str, Any]) -> tuple[str, ...]:
    return ()


@dataclass(frozen=True)
class Confirmation:
    title: str
    text: str
    details: tuple[str, ...] = ()
    # An accept's sources: what the person may tick, none ticked.
    choices: tuple[str, ...] | None = None


@dataclass(frozen=True)
class AuthoredRoute(WriteRoute):
    confirm: Callable[[dict[str, Any]], Confirmation]
    watch: Callable[[dict[str, Any]], Iterable[Path]]
    snapshot: Drafts = _none
    gate: Drafts = _none
    mode = "authored"


class ConfirmPayload(TypedDict):
    title: str
    text: str
    details: list[str]
    choices: list[str] | None
    expect: str
    snapshot: bool


class AuthoredResult(TypedDict):
    payload: dict[str, Any]
    snapshot: str | None
    gate: GatePayload | None


class ConfirmBody(Body):
    route: Text
    body: dict[str, Any]


def fingerprint(paths: Iterable[Path]) -> str:
    """Over each path and its bytes, or its absence: what the person saw."""
    found = hashlib.sha256()
    for path in sorted({Path(path) for path in paths}):
        found.update(path.as_posix().encode("utf-8") + b"\0")
        # A directory reads as absent: Windows refuses to open one with PermissionError.
        if path.is_file():
            data = path.read_bytes()
            found.update(str(len(data)).encode("ascii") + b"\0")
        else:
            data = ABSENT
        found.update(data)
    return found.hexdigest()


def dossier_files(draft: str) -> list[Path]:
    """The draft and every file directly in its dossier: every draft row's watch."""
    folder = dossier_dir(Path(draft))
    files = sorted(p for p in folder.iterdir() if p.is_file()) if folder.is_dir() else []
    return [Path(draft), *files]


def _kept(drafts: Iterable[str]) -> list[str]:
    return [draft for draft in drafts if dossier_files(draft)[1:]]


def _snapshot_words(route: AuthoredRoute, arguments: dict[str, Any]) -> tuple[str, ...]:
    drafts = route.snapshot(arguments)
    kept = set(_kept(drafts))
    return tuple(
        f"A snapshot of `{draft}` and its dossier is taken first."
        if draft in kept
        else f"`{draft}` has no dossier, so no snapshot is taken first."
        for draft in drafts
    )


def confirming(route: AuthoredRoute, arguments: dict[str, Any]) -> ConfirmPayload:
    said = route.confirm(arguments)
    return ConfirmPayload(
        title=said.title,
        text=said.text,
        details=[*said.details, *_snapshot_words(route, arguments)],
        choices=None if said.choices is None else list(said.choices),
        expect=fingerprint(route.watch(arguments)),
        snapshot=bool(_kept(route.snapshot(arguments))),
    )


def perform(route: AuthoredRoute, arguments: dict[str, Any], expect: str) -> AuthoredResult:
    if fingerprint(route.watch(arguments)) != expect:
        raise Conflict(CHANGED)
    label = None
    for draft in _kept(route.snapshot(arguments)):
        label = take_webapp_snapshot(Path(draft), str(route.row)).label
    payload = route.builder(**arguments, write_scope=UNRESTRICTED)
    gated = list(route.gate(arguments))
    gate = build_gate(gated, write_scope=READ) if gated else None
    return AuthoredResult(payload=dict(payload), snapshot=label, gate=gate)


def performed(home: str, path: str, arguments: dict[str, Any], expect: str) -> AuthoredResult:
    # A slow verb's, in a child: the route is found by name in its module,
    # since its callables do not cross the pipe.
    route = next(route for route in importlib.import_module(home).ROUTES if route.path == path)
    return perform(route, arguments, expect)


def _confirmed(route: AuthoredRoute) -> type[Body]:
    return create_model(  # type: ignore[call-overload]
        f"{route.body.__name__}Confirmed",
        __base__=route.body,
        expect=(Expect, ...),
    )


def endpoint(route: AuthoredRoute, home: str) -> Callable[..., Any]:
    async def write(request: Request, body: Body) -> JSONResponse:
        arguments = route.arguments(body)
        expect = body.expect  # type: ignore[attr-defined]
        if route.slow:
            asked = {"home": home, "path": route.path, "arguments": arguments, "expect": expect}
            return JSONResponse(await written(request, route, arguments, performed, **asked))
        run = functools.partial(perform, route, arguments, expect)
        return JSONResponse(await written(request, route, arguments, run))

    return typed(write, _confirmed(route))


def _validated(route: AuthoredRoute, body: dict[str, Any]) -> Body:
    try:
        return route.body.model_validate(body)
    except ValidationError as error:
        raise RequestValidationError(
            [{**found, "loc": ("body", "body", *found["loc"])} for found in error.errors()]
        ) from None


async def confirm(request: Request, body: ConfirmBody) -> JSONResponse:
    route = request.app.state.authored.get(body.route)
    if route is None:
        return JSONResponse(
            {"detail": f"`{body.route}` is not a write that asks first."}, status_code=422
        )
    arguments = route.arguments(_validated(route, body.body))
    return JSONResponse(await _executor.call(request, confirming, route, arguments))


def add(app: FastAPI, routes: tuple[AuthoredRoute, ...], home: str) -> None:
    for route in routes:
        app.state.authored[route.path] = route
        write = endpoint(route, home)
        app.add_api_route(route.path, write, methods=["POST"], response_model=None)


def add_confirm(app: FastAPI) -> None:
    app.state.authored = {}
    app.add_api_route("/api/confirm", confirm, methods=["POST"], response_model=None)
