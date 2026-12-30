"""The one handler of every read view built here: a route is data, the builder's own logic stays in
the core.
"""

import inspect
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Annotated, Any, get_origin, get_type_hints

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from chitragupta.core.policy.scope import READ
from chitragupta.core import results
from chitragupta.core.results import printed
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._paths import MAX_PATH, confined, refused

MAX_ITEMS = 64
MAX_COUNT = 10_000

Text = Annotated[str, StringConstraints(min_length=1, max_length=MAX_PATH)]
Many = Annotated[tuple[Text, ...], Field(max_length=MAX_ITEMS)]
Some = Annotated[tuple[Text, ...], Field(min_length=1, max_length=MAX_ITEMS)]
Count = Annotated[int, Field(ge=1, le=MAX_COUNT)]


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Draft(Query):
    draft: Text


class Book(Query):
    book: Text


def draft(model: Draft) -> str:
    return confined(model.draft, "draft")


def book(model: Book) -> str:
    return confined(model.book, "book")


@dataclass(frozen=True)
class ReadRoute:
    path: str
    query: type[Query]
    builder: Callable[..., Mapping[str, Any]]
    arguments: Callable[[Any], dict[str, Any]]
    hidden: tuple[str, ...] = ()
    # What only the webapp knows, added to the core's answer.
    extra: Callable[[Request, dict[str, Any]], dict[str, Any]] | None = None
    # A field's parameter in the command's generated spec, where the two names differ.
    renamed: Mapping[str, str] | None = None

    @property
    def leaf(self) -> str | None:
        return results.verb_of(self.builder)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self.query.model_fields)

    @property
    def slow(self) -> bool:
        return results.slow(self.builder)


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


# Only for the routes that had a handler of their own before they were rows: a bad request must get
# the answer it got then, in FastAPI's words and in that order. A new route is a `ReadRoute`.
@dataclass(frozen=True)
class LegacyReadRoute(ReadRoute):
    ignores_unknown: bool = False


def given(**values: Any) -> dict[str, Any]:
    """A field the request left out is dropped, so the builder's default applies as the CLI's
    does.
    """
    return {name: value for name, value in values.items() if value is not None}


def _many(field: Any) -> bool:
    return get_origin(field.annotation) is tuple


def _values(request: Request, query: type[Query]) -> dict[str, Any]:
    params = request.query_params
    return {
        name: params.getlist(name) if _many(field) else params[name]
        for name, field in query.model_fields.items()
        if name in params
    }


def _repeated(request: Request, query: type[Query]) -> list[dict]:
    params = request.query_params
    return [
        {"type": "repeated", "loc": ("query", name), "msg": "Give this once.", "input": None}
        for name, field in query.model_fields.items()
        if not _many(field) and len(params.getlist(name)) > 1
    ]


def validated(request: Request, query: type[Query]) -> Query:
    repeated = _repeated(request, query)
    if repeated:
        raise RequestValidationError(repeated)
    try:
        return query.model_validate(_values(request, query))
    except ValidationError as exc:
        errors = exc.errors(include_url=False, include_context=False)
        raise RequestValidationError(
            [{**error, "loc": ("query", *error["loc"])} for error in errors]
        ) from exc


async def _answered(request: Request, route: ReadRoute, arguments: dict[str, Any]) -> JSONResponse:
    kwargs = {**arguments, "write_scope": READ}
    if route.slow:
        payload = await _spare.call(request, "read", route.builder, **kwargs)
    else:
        payload = await _executor.call(request, route.builder, **kwargs)
    if route.extra:
        payload = {**payload, **route.extra(request, arguments)}
    return JSONResponse(printed(payload, route.hidden))


def endpoint(route: ReadRoute) -> Callable[..., Any]:
    # `refused` runs before validation, so an undeclared key such as `write` never reaches the
    # builder.
    async def read(request: Request) -> JSONResponse:
        refusal = refused(request, route.query.model_fields)
        if refusal:
            return refusal
        return await _answered(request, route, route.arguments(validated(request, route.query)))

    return read


def _declaring(read: Callable[..., Any], query: type[Query]) -> Callable[..., Any]:
    hints = get_type_hints(query, include_extras=True)
    keyword = inspect.Parameter.KEYWORD_ONLY
    read.__signature__ = inspect.Signature(  # type: ignore[attr-defined]
        [
            inspect.Parameter("request", keyword, annotation=Request),
            *(
                inspect.Parameter(
                    name,
                    keyword,
                    annotation=hints[name],
                    default=inspect.Parameter.empty if field.is_required() else field.default,
                )
                for name, field in query.model_fields.items()
            ),
        ]
    )
    return read


def legacy_endpoint(route: LegacyReadRoute) -> Callable[..., Any]:
    """FastAPI checks the values, then the keys and the path's shape are checked, in that order."""

    async def read(request: Request, **values: Any) -> JSONResponse:
        if not route.ignores_unknown:
            named = {name: values.get(name) for name in ("draft", "book")}
            refusal = refused(request, route.query.model_fields, **named)
            if refusal:
                return refusal
        arguments = route.arguments(route.query.model_construct(**values))
        return await _answered(request, route, arguments)

    return _declaring(read, route.query)


def add(app: FastAPI, routes: tuple[ReadRoute, ...]) -> None:
    for route in routes:
        made = legacy_endpoint if isinstance(route, LegacyReadRoute) else endpoint
        app.add_api_route(route.path, made(route), methods=["GET"], response_model=None)


def add_hand(app: FastAPI, routes: tuple[HandRoute, ...]) -> None:
    for route in routes:
        app.add_api_route(route.path, route.endpoint, methods=["GET"], response_model=None)
