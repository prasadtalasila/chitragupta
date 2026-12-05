"""The one handler of every write route (#1270): a route is data, its
builder's own logic stays in the core, and it runs on the core executor as
a person's click, under no scope but the one the click carries."""

import asyncio
import inspect
import json
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from chitragupta.core.policy.scope import UNRESTRICTED
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor
from chitragupta.webapp._routes._reads import Text

BUSY = "This output is already being produced; its result will be on disk when it finishes."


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

    @property
    def unprinted(self) -> tuple[str, ...]:
        """The payload's keys `--json` does not print yet, which a route
        returns all the same (the Redline button needs `redline`)."""
        return getattr(sys.modules[self.builder.__module__], "NOT_YET_PRINTED", ())


def _key(route: WriteRoute, arguments: Mapping[str, Any]) -> str:
    return route.path + json.dumps(arguments, sort_keys=True, default=str)


# From the core's own future, not the route's `finally`: a client that leaves
# cancels the route's await while the call runs on, and a reload's click must
# still meet the 409 until the call ends.
def _released(writing: set[str], key: str) -> Callable[[asyncio.Future], None]:
    def release(future: asyncio.Future) -> None:
        writing.discard(key)
        if not future.cancelled():
            future.exception()

    return release


def begun(
    request: Request, route: WriteRoute, arguments: Mapping[str, Any], fn: Callable, /, **kwargs
) -> asyncio.Future:
    """`fn` on the core executor, refused while the same write is in flight."""
    key = _key(route, arguments)
    writing = request.app.state.writing
    if key in writing:
        raise Conflict(BUSY)
    future = _executor.begin(request.app.state.core, fn, **kwargs)
    writing.add(key)
    future.add_done_callback(_released(writing, key))
    return future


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
        future = begun(
            request, route, arguments, route.builder, **arguments, write_scope=UNRESTRICTED
        )
        return JSONResponse(await asyncio.shield(future))

    return typed(write, route.body)


def add(app: FastAPI, routes: tuple[WriteRoute, ...]) -> None:
    for route in routes:
        app.add_api_route(route.path, endpoint(route), methods=["POST"], response_model=None)
