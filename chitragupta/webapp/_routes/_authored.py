"""Tier 4: a person's write to what they authored or sign off. A route runs only with the `expect`
that `POST /api/confirm` gave for the same body, checked again just before the builder, in the same
call.
"""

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

from chitragupta.core.journal import refuse_in_flight
from chitragupta.core.draft.citation_gate import GatePayload, build_gate
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._rollback import take_webapp_snapshot
from chitragupta.core.policy import rows
from chitragupta.core.policy.scope import READ, UNRESTRICTED
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._routes._reads import Text
from chitragupta.webapp._routes._writes import Body, WriteRoute, body_key, typed, written

CHANGED = "This changed after you confirmed it. Look again before you go on."
WRITING = (
    "The agent is still working on this draft. Wait for it to finish, or stop its turn if one is "
    "running."
)
ROLLING = (
    "This draft is being rolled back. Wait for the rollback to finish, then look at the draft "
    "again before you write."
)

# Left out of a snapshot's name. A test holds that two commands never get the same one.
_LAYERS = frozenset({"draft", "review", "corpus"})
_DO_IT = frozenset({"--apply", "--force"})

Expect = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Drafts = Callable[[dict[str, Any]], tuple[str, ...]]


class Changed(Conflict):
    """A Save of text whose file moved since it was read: the page then offers both texts."""

    REASON = "changed"


def _none(_arguments: dict[str, Any]) -> tuple[str, ...]:
    return ()


@dataclass(frozen=True)
class Confirmation:
    title: str
    text: str
    details: tuple[str, ...] = ()
    choices: tuple[str, ...] | None = None
    # The button's words, where the write now does something else than its button said.
    action: str | None = None
    # Nothing to confirm, for the reason `text` gives.
    blocked: bool = False


def said(title: str, text: str) -> Callable[[dict[str, Any]], Confirmation]:
    return lambda arguments: Confirmation(title, text.format(**arguments))


@dataclass(frozen=True)
class AuthoredRoute(WriteRoute):
    confirm: Callable[[dict[str, Any]], Confirmation]
    watch: Callable[[dict[str, Any]], Iterable[Path]]
    snapshot: Drafts = _none
    gate: Drafts = _none
    # The drafts, or `figures/` folders, a builder writes in that `snapshot` and `gate` leave out,
    # so the refusal sees them.
    writes: Drafts = _none
    # Whether `confirm` itself takes seconds: it then leaves the core thread for a slot kept for
    # confirmations, and an identical one still running is joined, not refused.
    slow_confirm: bool = False
    mode = "authored"


class ConfirmPayload(TypedDict):
    title: str
    text: str
    details: list[str]
    choices: list[str] | None
    expect: str
    snapshot: bool
    action: str | None
    blocked: bool


class AuthoredResult(TypedDict):
    payload: dict[str, Any]
    snapshot: str | None
    gate: GatePayload | None


class ConfirmBody(Body):
    route: Text
    body: dict[str, Any]


def dossier_files(draft: str) -> list[Path]:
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
    # First: a change made while the words are worked out must not be vouched for.
    expect = watched(route, arguments)
    said = route.confirm(arguments)
    return ConfirmPayload(
        title=said.title,
        text=said.text,
        details=[*said.details, *_snapshot_words(route, arguments)],
        choices=None if said.choices is None else list(said.choices),
        expect=expect,
        snapshot=bool(_kept(route.snapshot(arguments))),
        action=said.action,
        blocked=said.blocked,
    )


def kind_of(route: AuthoredRoute) -> str:
    """The command a snapshot is taken before, such as `apply-renames` or `style-from`."""
    row = rows.BY_NUMBER[route.row]
    layer, *words = row.verb.split()
    if layer not in _LAYERS:
        words = [layer, *words]
    if words[0] == "dossier":
        words = words[1:]
    flags = [flag.removeprefix("--") for flag in row.flags if flag not in _DO_IT]
    return "-".join([*words, *flags])


def perform(route: AuthoredRoute, arguments: dict[str, Any], expect: str) -> AuthoredResult:
    if watched(route, arguments) != expect:
        raise Conflict(CHANGED)
    label, kept = None, _kept(route.snapshot(arguments))
    # Before any snapshot: a write the journal refuses must leave none behind.
    refuse_in_flight("The write", [path for draft in kept for path in dossier_files(draft)])
    for draft in kept:
        label = take_webapp_snapshot(Path(draft), kind_of(route)).label
    payload = route.builder(**arguments, write_scope=UNRESTRICTED)
    gated = list(route.gate(arguments))
    gate = build_gate(gated, write_scope=READ) if gated else None
    return AuthoredResult(payload=dict(payload), snapshot=label, gate=gate)


# In a child the route is found by name in its module, since its callables
# do not cross the pipe.
def _named(home: str, path: str) -> AuthoredRoute:
    return next(route for route in importlib.import_module(home).ROUTES if route.path == path)


# Over the route and its arguments as well as the files: an `expect` confirmed for one body never
# runs another.
def watched(route: AuthoredRoute, arguments: dict[str, Any]) -> str:
    seen = fingerprint(route.watch(arguments)) + "\0" + body_key(route, arguments)
    return hashlib.sha256(seen.encode("utf-8")).hexdigest()


def performed(home: str, path: str, values: dict[str, Any], expect: str) -> AuthoredResult:
    return perform(_named(home, path), values, expect)


def asked(home: str, path: str, values: dict[str, Any]) -> ConfirmPayload:
    return confirming(_named(home, path), values)


def _confirmed(route: AuthoredRoute) -> type[Body]:
    return create_model(  # type: ignore[call-overload]
        f"{route.body.__name__}Confirmed",
        __base__=route.body,
        expect=(Expect, ...),
    )


def _drafts_written(route: AuthoredRoute, arguments: dict[str, Any]) -> set[str]:
    # One function often gives two of them, and a restore's reads the whole backup.
    named = {route.snapshot, route.gate, route.writes}
    return {draft for drafts in named for draft in drafts(arguments)}


# Before the write is queued: a bound agent still working, or a rollback, may write the same draft.
def refuse_held(request: Request, drafts: Iterable[str]) -> list[Any]:
    held = [session for draft in drafts for session in request.app.state.sessions.bound_to(draft)]
    if any(session.rolling for session in held):
        raise Conflict(ROLLING)
    if any(session.working for session in held):
        raise Conflict(WRITING)
    return held


async def _refuse_while_writing(
    request: Request, route: AuthoredRoute, arguments: dict[str, Any]
) -> None:
    refuse_held(request, await _executor.call(request, _drafts_written, route, arguments))


def endpoint(route: AuthoredRoute, home: str) -> Callable[..., Any]:
    async def write(request: Request, body: Body) -> JSONResponse:
        arguments = route.arguments(body)
        await _refuse_while_writing(request, route, arguments)
        expect = body.expect  # type: ignore[attr-defined]
        if route.pooled:
            named = {"home": home, "path": route.path, "values": arguments, "expect": expect}
            return JSONResponse(await written(request, route, arguments, performed, **named))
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
    found = request.app.state.authored.get(body.route)
    if found is None:
        return JSONResponse(
            {"detail": f"`{body.route}` is not a write that asks first."}, status_code=422
        )
    route, home = found
    arguments = route.arguments(_validated(route, body.body))
    if route.slow_confirm:
        named = {"home": home, "path": route.path, "values": arguments}
        seen = await _executor.call(request, watched, route, arguments)
        return JSONResponse(await _spare.confirm(request, seen, asked, **named))
    return JSONResponse(await _executor.call(request, confirming, route, arguments))


def add(app: FastAPI, routes: tuple[AuthoredRoute, ...], home: str) -> None:
    for route in routes:
        app.state.authored[route.path] = (route, home)
        write = endpoint(route, home)
        app.add_api_route(route.path, write, methods=["POST"], response_model=None)


def add_confirm(app: FastAPI) -> None:
    app.state.authored = {}
    app.add_api_route("/api/confirm", confirm, methods=["POST"], response_model=None)
