import inspect
import typing

import pytest
from fastapi.routing import APIRoute

from chitragupta.core import results
from chitragupta.core.policy import rows
from chitragupta.core.refusals import OutsideProject
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import draft_writes
from tests.webapp.conftest import PORT, TOKEN, idle_sessions, make_app_dir

MODULES = (draft_writes,)
ROUTES = [route for module in MODULES for route in module.ROUTES]
NOT_YET = {7, 20, 30, 38, 51, 52, 53, 59, 60, 61, 64, 68, 70, 72, 74, 76, 78, 80, 81, 82}
NOT_YET |= {84, 85, 94, 95}
DEFERRED = {8: "#1277", 9: "#1277"}
TIER_2 = {row.number for row in rows.ROWS if row.tier == 2}
OUTSIDE = "../outside"
SAMPLES = {
    "output_format": "md",
    "csl": "styles/a.csl",
    "index_terms": "terms.md",
}


def _row(route) -> rows.Row:
    return next(row for row in rows.ROWS if row.number == route.row)


def _value(name, annotation):
    if name in SAMPLES:
        return SAMPLES[name]
    for each in (annotation, *typing.get_args(annotation)):
        if typing.get_origin(each) is typing.Literal:
            return typing.get_args(each)[0]
        if each is bool:
            return True
        if each is int:
            return 1
        if typing.get_origin(each) is tuple:
            return (_value(name, typing.get_args(each)[0]),)
    return "content/drafts/a.md"


def _model(route, *, full=False, **values):
    fields = route.body.model_fields
    chosen = {n: _value(n, f.annotation) for n, f in fields.items() if full or f.is_required()}
    return route.body.model_validate({**chosen, **values})


def _bound(route, model) -> dict:
    bound = inspect.signature(route.builder).bind(**route.arguments(model))
    bound.apply_defaults()
    return dict(bound.arguments)


def test_every_tier_2_row_has_a_route_or_waits_for_a_named_slice_or_issue():
    routed = [route.row for route in ROUTES]
    assert len(routed) == len(set(routed))
    assert set(routed) | NOT_YET | set(DEFERRED) == TIER_2
    assert not set(routed) & (NOT_YET | set(DEFERRED))
    assert len(TIER_2) == 27


def test_each_route_is_one_authenticated_post_the_app_registers(tmp_path):
    app = build_app(
        port=PORT,
        token=TOKEN,
        static_dir=make_app_dir(tmp_path / "app"),
        sessions=idle_sessions(tmp_path),
    )
    posts = {r.path for r in app.app.routes if isinstance(r, APIRoute) and "POST" in r.methods}
    assert {route.path for route in ROUTES} <= posts
    assert len({route.path for route in ROUTES}) == len(ROUTES)


@pytest.mark.parametrize("route", ROUTES, ids=lambda route: route.path)
def test_each_route_calls_the_builder_of_its_rows_verb(route):
    assert route.builder in results.REGISTRY[_row(route).verb]


@pytest.mark.parametrize("full", [False, True], ids=["least", "every-field"])
@pytest.mark.parametrize("route", ROUTES, ids=lambda route: route.path)
def test_each_route_selects_exactly_its_own_row_besides_the_base(root, route, full):
    row = _row(route)
    selected = {
        found.number for found in rows.matching(row.verb, _bound(route, _model(route, full=full)))
    }
    assert selected == {route.row, rows.base_row(row.verb).number}


@pytest.mark.parametrize("route", ROUTES, ids=lambda route: route.path)
def test_a_bodys_fields_are_its_builders_own_parameter_names(route):
    parameters = inspect.signature(route.builder).parameters
    assert set(route.body.model_fields) <= set(parameters)


def _path_fields(route) -> list[str]:
    invocation = results.INVOCATIONS[_row(route).verb]
    paths = {
        argument.name
        for argument in invocation.arguments
        if getattr(argument, "kind", None) == "path"
    }
    return sorted(paths & set(route.body.model_fields))


PATH_FIELDS = [(route, name) for route in ROUTES for name in _path_fields(route)]


@pytest.mark.parametrize(
    "route, name", PATH_FIELDS, ids=[f"{route.path}:{name}" for route, name in PATH_FIELDS]
)
def test_every_path_a_body_takes_is_confined(root, route, name):
    with pytest.raises(OutsideProject, match=f"^`{name}` resolves outside "):
        route.arguments(_model(route, full=True, **{name: OUTSIDE}))


def test_the_routes_take_every_path_argument_their_bodies_name():
    assert {route.path for route, _ in PATH_FIELDS} == {route.path for route in ROUTES}
