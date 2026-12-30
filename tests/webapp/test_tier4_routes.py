import inspect

import pytest
from fastapi.routing import APIRoute

from chitragupta.core import config, results
from chitragupta.core.policy import rows
from chitragupta.core.refusals import OutsideProject
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import (
    _authored,
    book_authored,
    declare_authored,
    draft_authored,
    profile_cards,
    project_authored,
    reader_known,
    init_draft_authored,
    retrieve_authored,
    skeleton_authored,
    style_authored,
)
from tests.webapp.conftest import PORT, TOKEN, idle_sessions, make_app_dir
from tests.webapp.test_tier2_routes import _bound, _value

MODULES = (
    draft_authored,
    book_authored,
    retrieve_authored,
    project_authored,
    style_authored,
    init_draft_authored,
    declare_authored,
    skeleton_authored,
    profile_cards,
    reader_known,
)
ALSO = {"/api/draft/dossier/init/draft": {103, 114, 156}}
ROUTES = [route for module in MODULES for route in module.ROUTES]
SAMPLES = {
    "draft": "content/drafts/a.md",
    "log": "content/drafts/a.md",
    "label": "a label",
    "book": "content/drafts/b",
    "language": "en-GB",
    "base": "0123456789ab",
    "archive": "drafts-a.tar.gz",
    "paths": ("content/drafts/f/figures/flow.tex",),
    "figures_dir": "content/drafts/f/figures",
    "name": "flow",
    "scope": {"reader": "Engineers"},
    "sections": [{"heading": "Scope"}],
    "settle": [["0a1b2c3d", "same"]],
    "digest": "0123456789ab",
    "new_name": "a-copy",
    "card": "a-card",
    "knows": "3fa9c21a",
    "forgets": "broker",
}


@pytest.fixture
def drafts(root, monkeypatch):
    found = root / "content" / "drafts"
    found.mkdir(parents=True)
    monkeypatch.setattr(config, "DRAFTS_DIR", found)
    monkeypatch.setattr(init_draft_authored, "recorded_genre", lambda _dossier: "survey")
    return found


def _row(route) -> rows.Row:
    return next(row for row in rows.ROWS if row.number == route.row)


def _model(route, *, full=False, **values):
    fields = route.body.model_fields
    chosen = {
        name: SAMPLES.get(name) or _value(name, field.annotation)
        for name, field in fields.items()
        if full or field.is_required()
    }
    return route.body.model_validate({**chosen, **values})


def test_each_route_is_one_post_the_app_registers_and_confirms(tmp_path):
    app = build_app(
        port=PORT,
        token=TOKEN,
        static_dir=make_app_dir(tmp_path / "app"),
        sessions=idle_sessions(tmp_path),
    )
    posts = {r.path for r in app.app.routes if isinstance(r, APIRoute) and "POST" in r.methods}
    assert {route.path for route in ROUTES} | {"/api/confirm"} <= posts
    assert set(app.app.state.authored) == {route.path for route in ROUTES}


@pytest.mark.parametrize("route", ROUTES, ids=lambda route: route.path)
def test_each_route_is_an_authored_route_calling_its_rows_builder(route):
    assert isinstance(route, _authored.AuthoredRoute)
    assert route.builder in results.REGISTRY[_row(route).verb]


@pytest.mark.parametrize("full", [False, True], ids=["least", "every-field"])
@pytest.mark.parametrize("route", ROUTES, ids=lambda route: route.path)
def test_a_bodys_arguments_select_its_row_and_the_verbs_base_only(drafts, route, full):
    verb = _row(route).verb
    bound = _bound(route, _model(route, full=full))
    also = ALSO.get(route.path, set()) if full else set()
    assert sorted(found.number for found in rows.matching(verb, bound)) == sorted(
        {route.row, rows.base_row(verb).number} | also
    )


@pytest.mark.parametrize("route", ROUTES, ids=lambda route: route.path)
def test_a_bodys_fields_are_its_builders_own_parameter_names(route):
    parameters = inspect.signature(route.builder).parameters
    assert set(route.body.model_fields) <= set(parameters)
    assert "expect" not in route.body.model_fields


@pytest.mark.parametrize("route", ROUTES, ids=lambda route: route.path)
def test_no_body_takes_a_write_selector(route):
    assert not {"outline", "apply", "force", "check", "dry_run", "write"} & set(
        route.body.model_fields
    )


DRAFT_ROUTES = [route for route in ROUTES if "draft" in route.body.model_fields]


@pytest.mark.parametrize("route", DRAFT_ROUTES, ids=lambda route: route.path)
def test_every_draft_a_body_takes_is_confined_to_the_drafts_folder(root, drafts, route):
    (drafts / "out").symlink_to(root)
    with pytest.raises(OutsideProject, match="^`draft` resolves outside the drafts folder"):
        route.arguments(_model(route, full=True, draft="content/drafts/out/a.md"))
