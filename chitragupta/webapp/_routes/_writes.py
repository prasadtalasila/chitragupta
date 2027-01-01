"""The one handler of every write route: a route is data, its builder's own logic stays in the core.
It runs on the core executor, or a slow verb's in a process of `_spare.py`'s, under no scope but the
one the click carries.
"""

import asyncio
import functools
import inspect
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from chitragupta.core import results
from chitragupta.core.policy import rows
from chitragupta.core.policy.scope import UNRESTRICTED
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._queue import Cost
from chitragupta.webapp._routes._reads import Text, takes_lane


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
    # The words of the page's button. None where the CLI reads the text from stdin, so the command's
    # spec has no field for it and the page has no form.
    label: str | None = field(kw_only=True)
    # A field's parameter in the command's generated spec, where the two names differ.
    renamed: Mapping[str, str] | None = field(default=None, kw_only=True)
    # Every field as the form shows them, where the body has another order: a bad body's errors come
    # in the body's.
    order: tuple[str, ...] | None = field(default=None, kw_only=True)
    # The payload keys (a dotted path into a nested one) that name a file `GET /api/output` serves.
    files: tuple[str, ...] = field(default=(), kw_only=True)
    # Drawn as a second button on the read view of the same command, which sends that view's values
    # the route takes; otherwise its own entry.
    beside: bool = field(default=False, kw_only=True)
    # Set, the call runs in the lane at this cost; unset, only a slow verb's builder does.
    cost: Cost | None = field(default=None, kw_only=True)
    # For a route whose cost depends on the call, in place of `cost`.
    priced: Callable[[Mapping[str, Any]], Cost] | None = field(default=None, kw_only=True)
    mode = "write"

    @property
    def leaf(self) -> str:
        return rows.BY_NUMBER[self.row].verb

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self.body.model_fields)

    @property
    def unprinted(self) -> tuple[str, ...]:
        """The payload's keys `--json` does not print yet, which a route returns all the same."""
        return results.unprinted(self.builder)

    def cost_of(self, arguments: Mapping[str, Any]) -> Cost:
        return self.priced(arguments) if self.priced else self.cost or Cost.SLOW

    @property
    def pooled(self) -> bool:
        return takes_lane(self.cost, self.builder)


def body_key(route: WriteRoute, arguments: Mapping[str, Any]) -> str:
    return route.path + json.dumps(arguments, sort_keys=True, default=str)


def in_flight(request: Request, path: str, draft: Any) -> bool:
    """Whether `written` would refuse an identical write now: a page asks before sending."""
    return request.app.state.writing.holds(path, str(draft))


# From the core's own future, not the route's `finally`: a client that leaves cancels the route's
# await while the call runs on, and a second click must still meet the 409 until the call ends.
def _released(release: Callable[[], None]) -> Callable[[asyncio.Future], None]:
    def done(future: asyncio.Future) -> None:
        release()
        if not future.cancelled():
            future.exception()

    return done


async def written(
    request: Request, route: WriteRoute, arguments: Mapping[str, Any], fn: Callable, /, **kwargs
) -> Any:
    """Refused while the same write is in flight."""
    release = request.app.state.writing.claim(
        body_key(route, arguments), str(arguments.get("draft")), route.path, route.excludes
    )
    try:
        queued = None
        if route.pooled:
            cost = route.cost_of(arguments)
            queued = _spare.begin(request, route.mode, fn, cost=cost, **kwargs)
        if queued is None:
            future = _executor.begin(request.app.state.core, fn, **kwargs)
        else:
            future = asyncio.wrap_future(queued)
    except BaseException:
        release()
        raise
    if queued is not None:
        stop = functools.partial(request.app.state.spares.stop, queued)
        request.app.state.writing.stoppable(body_key(route, arguments), stop)
    future.add_done_callback(_released(release))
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
