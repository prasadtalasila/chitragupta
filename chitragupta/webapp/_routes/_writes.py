"""The one handler of every write route (#1270): a route is data, its
builder's own logic stays in the core, and it runs on the core executor,
or a slow verb's in a process of `_spare.py`'s (#1420), as a person's
click, under no scope but the one the click carries."""

import asyncio
import inspect
import json
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from chitragupta.core import results
from chitragupta.core.policy.scope import UNRESTRICTED
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._routes._reads import Text

BUSY = (
    "This output is already being produced, so this request was dropped and did not run; "
    "the result will be on disk when the first one finishes."
)


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DraftBody(Body):
    draft: Text


@dataclass(frozen=True)
class WriteRoute:
    path: str
    row: int
    body: type[Body]
    builder: Callable[..., Mapping[str, Any]]
    arguments: Callable[[Any], dict[str, Any]]
    # A run of one of these routes on the same draft refuses this one;
    # both sides must list each other.
    excludes: tuple[str, ...] = field(default=(), kw_only=True)
    mode = "write"

    @property
    def unprinted(self) -> tuple[str, ...]:
        """The payload's keys `--json` does not print yet, which a route
        returns all the same (the Redline button needs `redline`)."""
        return getattr(sys.modules[self.builder.__module__], "NOT_YET_PRINTED", ())

    @property
    def slow(self) -> bool:
        return results.slow(self.builder)


@dataclass(frozen=True)
class SpareRoute(WriteRoute):
    """A write of a quick verb that a page sends on its own, after every
    save: it runs in the slow lane so it never holds the core thread."""

    @property
    def slow(self) -> bool:
        return True


def _key(route: WriteRoute, arguments: Mapping[str, Any]) -> str:
    return route.path + json.dumps(arguments, sort_keys=True, default=str)


def in_flight(request: Request, path: str, draft: Any) -> bool:
    """Whether a write of the route at `path` for `draft` is running, as
    `written` would refuse an identical one: a page asks before sending."""
    named = str(draft)
    return any(
        key.startswith(path + "{") and json.loads(key[len(path) :]).get("draft") == named
        for key in request.app.state.writing
    )


# From the core's own future, not the route's `finally`: a client that leaves
# cancels the route's await while the call runs on, and a reload's click must
# still meet the 409 until the call ends.
def _released(writing: set[str], key: str) -> Callable[[asyncio.Future], None]:
    def release(future: asyncio.Future) -> None:
        writing.discard(key)
        if not future.cancelled():
            future.exception()

    return release


async def written(
    request: Request, route: WriteRoute, arguments: Mapping[str, Any], fn: Callable, /, **kwargs
) -> Any:
    """`fn` on the core executor, or in the slow lane for a slow verb,
    refused while the same write is in flight."""
    key = _key(route, arguments)
    writing = request.app.state.writing
    if key in writing or any(in_flight(request, p, arguments["draft"]) for p in route.excludes):
        raise _spare.Dropped(BUSY)
    queued = _spare.begin(request, route.mode, fn, **kwargs) if route.slow else None
    if queued is None:
        future = _executor.begin(request.app.state.core, fn, **kwargs)
    else:
        future = asyncio.wrap_future(queued)
    writing.add(key)
    future.add_done_callback(_released(writing, key))
    if queued is None:
        return await asyncio.shield(future)
    return await _spare.waited(request, queued, future)


def typed(write: Callable[..., Any], body: type[BaseModel]) -> Callable[..., Any]:
    signature = inspect.signature(write)
    write.__signature__ = signature.replace(  # type: ignore[attr-defined]
        parameters=[
            signature.parameters["request"],
            signature.parameters["body"].replace(annotation=body),
        ]
    )
    return write


def endpoint(route: WriteRoute) -> Callable[..., Any]:
    async def write(request: Request, body: Body) -> JSONResponse:
        arguments = route.arguments(body)
        payload = await written(
            request, route, arguments, route.builder, **arguments, write_scope=UNRESTRICTED
        )
        return JSONResponse(payload)

    return typed(write, route.body)


def add(app: FastAPI, routes: tuple[WriteRoute, ...]) -> None:
    for route in routes:
        app.add_api_route(route.path, endpoint(route), methods=["POST"], response_model=None)
