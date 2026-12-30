"""The record of a read written by hand. Its handler stays in its own module."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI
from fastapi.routing import APIRoute

from chitragupta.core import results


@dataclass(frozen=True)
class HandRoute:
    """A read whose handler no row can describe, and which the page offers all the same."""

    path: str
    endpoint: Callable[..., Any]
    builder: Callable[..., Mapping[str, Any]]
    renamed: Mapping[str, str] | None = None
    # A query field with no parameter in the command's spec, and why.
    only: Mapping[str, str] | None = None
    # A query field the route takes once although its parameter repeats.
    single: tuple[str, ...] = ()
    # The route lets the field be left out although its parameter is required: another field (in
    # `only`) can stand in for it.
    optional: tuple[str, ...] = ()

    @property
    def leaf(self) -> str | None:
        return results.verb_of(self.builder)

    @property
    def names(self) -> tuple[str, ...]:
        route = APIRoute(self.path, self.endpoint, response_model=None)
        return tuple(param.alias for param in route.dependant.query_params)


def add(app: FastAPI, routes: tuple[HandRoute, ...]) -> None:
    for route in routes:
        app.add_api_route(route.path, route.endpoint, methods=["GET"], response_model=None)
