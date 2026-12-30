"""The one handler of every read view built here: a route is data, the builder's own logic stays in
the core.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Annotated, Any, get_origin

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
)

from chitragupta.core.policy.scope import READ
from chitragupta.core import results
from chitragupta.core.profile.cards import named, reader_named
from chitragupta.core.results import printed
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._paths import MAX_PATH, confined, refused

MAX_ITEMS = 64
MAX_COUNT = 10_000

Text = Annotated[str, StringConstraints(min_length=1, max_length=MAX_PATH)]
Many = Annotated[tuple[Text, ...], Field(max_length=MAX_ITEMS)]
Some = Annotated[tuple[Text, ...], Field(min_length=1, max_length=MAX_ITEMS)]
Count = Annotated[int, Field(ge=1, le=MAX_COUNT)]
# Checked before any file is read or named; a refusal that does not echo a hostile name.
CardName = Annotated[str, AfterValidator(named)]
ReaderName = Annotated[str, AfterValidator(reader_named)]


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

    @property
    def slow(self) -> bool:
        return results.slow(self.builder)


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


def endpoint(route: ReadRoute) -> Callable[[Request], Any]:
    # `refused` runs before validation, so an undeclared key such as `write` never reaches the
    # builder.
    async def read(request: Request) -> JSONResponse:
        refusal = refused(request, route.query.model_fields)
        if refusal:
            return refusal
        arguments = route.arguments(validated(request, route.query))
        kwargs = {**arguments, "write_scope": READ}
        if route.slow:
            payload = await _spare.call(request, "read", route.builder, **kwargs)
        else:
            payload = await _executor.call(request, route.builder, **kwargs)
        if route.extra:
            payload = {**payload, **route.extra(request, arguments)}
        return JSONResponse(printed(payload, route.hidden))

    return read


def add(app: FastAPI, routes: tuple[ReadRoute, ...]) -> None:
    for route in routes:
        app.add_api_route(route.path, endpoint(route), methods=["GET"], response_model=None)
