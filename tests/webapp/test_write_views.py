import json

import pytest

from chitragupta.core.policy import rows
from chitragupta.webapp._routes import write_views
from chitragupta.webapp._routes.read_views import VIEWS as READ_VIEWS
from tests.webapp.test_read_views import SPECS, _spec

VIEWS = (*write_views.VIEWS, *write_views.AUTHORED)
ROUTES = {route.path: route for module in write_views.MODULES for route in module.ROUTES}
READS = {view.leaf: view for view in READ_VIEWS}


def _verb(path: str) -> str:
    return next(row.verb for row in rows.ROWS if row.number == ROUTES[path].row)


def _properties(leaf: str) -> dict:
    schema = json.loads((SPECS / f"{leaf.replace(' ', '/')}.schema.json").read_text("utf-8"))
    defs = schema.get("$defs", {})
    shapes = (
        [schema]
        if "properties" in schema
        else [defs[member["$ref"].rsplit("/", 1)[1]] for member in schema["anyOf"]]
    )
    return {name: (field, defs) for shape in shapes for name, field in shape["properties"].items()}


def _key_in(leaf: str, key: str) -> bool:
    head, _, tail = key.partition(".")
    found = _properties(leaf).get(head)
    if found is None or not tail:
        return found is not None
    field, defs = found
    refs = [each["$ref"] for each in field.get("anyOf", [field]) if "$ref" in each]
    return any(tail in defs[ref.rsplit("/", 1)[1]]["properties"] for ref in refs)


def test_every_write_route_has_one_view_or_says_why_not_and_every_view_a_route():
    assert sorted(view.path for view in VIEWS) == sorted(set(ROUTES) - write_views.NO_FORM)
    assert write_views.NO_FORM <= set(ROUTES)


@pytest.mark.parametrize("view", VIEWS, ids=lambda view: view.path)
def test_each_views_fields_are_its_routes_body_and_its_leafs_parameters(view):
    spec = _spec(view.leaf)
    assert view.leaf == _verb(view.path)
    assert set(view.fields) == set(ROUTES[view.path].body.model_fields)
    assert {dest for dest in view.fields.values()} <= set(spec)


@pytest.mark.parametrize("view", [view for view in VIEWS if view.files], ids=lambda v: v.path)
def test_each_file_a_view_offers_is_a_key_of_its_payload(view):
    unprinted = ROUTES[view.path].unprinted
    assert [key for key in view.files if key not in unprinted and not _key_in(view.leaf, key)] == []


@pytest.mark.parametrize("view", [view for view in VIEWS if view.beside], ids=lambda v: v.path)
def test_a_button_beside_a_read_view_needs_only_values_that_view_holds(view):
    body = ROUTES[view.path].body.model_fields
    required = {name for name, field in body.items() if field.is_required()}
    assert required <= set(READS[view.leaf].fields)


def test_the_key_check_finds_a_key_no_payload_has():
    assert not _key_in("draft render", "outputs")
    assert not _key_in("figure look", "look.nowhere")
    assert _key_in("figure look", "page.png")


def test_write_views_json_lists_each_view_with_its_routes_unprinted_keys():
    written = json.loads((SPECS / "webapp" / "write-views.json").read_text("utf-8"))
    views = sorted(VIEWS, key=lambda view: view.path)
    assert written == [view.document(ROUTES[view.path].unprinted) for view in views]
    redline = next(entry for entry in written if entry["path"] == "/api/draft/diff/redline")
    assert redline["unprinted"] == ["report_file", "redline"]
    assert redline["files"] == ["redline", "report_file"]


def test_a_view_asks_first_exactly_when_its_route_is_tier_4():
    assert {view.path for view in VIEWS if view.confirm} == {
        path for path, route in ROUTES.items() if rows.BY_NUMBER[route.row].tier == 4
    } - write_views.NO_FORM
