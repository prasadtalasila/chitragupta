import dataclasses
import json

import pytest

from chitragupta.core.draft.registry._commands import build_registry_build
from chitragupta.core.policy import rows
from chitragupta.webapp._routes import page_views
from chitragupta.webapp._routes._writes import DraftBody, WriteRoute
from tests.webapp.test_read_views import SPECS, _spec

ROUTES = {route.path: route for route in page_views.write_routes()}
VIEWS = {view["path"]: view for view in page_views.writes()}
READS = {view["leaf"]: view for view in page_views.reads()}


NO_FORM = {"/api/draft/tldr/write", "/api/draft/style-notes/write", "/api/draft/spec/write"}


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


def test_each_write_route_is_one_view_but_the_three_the_cli_feeds_from_stdin():
    assert {path for path, route in ROUTES.items() if route.label is None} == NO_FORM
    assert set(VIEWS) == set(ROUTES) - NO_FORM
    assert len(ROUTES) == len(page_views.write_routes())


def test_a_write_route_names_its_button_or_says_that_it_has_none():
    with pytest.raises(TypeError, match="label"):
        WriteRoute("/api/x", 51, DraftBody, build_registry_build, dict)


def _unknown_fields(route) -> list[str]:
    view = page_views.write_view(route)
    return [dest for dest in view["fields"].values() if dest not in _spec(view["leaf"])]


@pytest.mark.parametrize("path", VIEWS)
def test_each_views_fields_are_its_leafs_parameters(path):
    assert _unknown_fields(ROUTES[path]) == []


def test_the_field_check_finds_a_name_the_command_does_not_have():
    evidence = ROUTES["/api/draft/evidence"]
    assert _unknown_fields(dataclasses.replace(evidence, renamed=None)) == ["draft"]


@pytest.mark.parametrize(
    "change, said",
    [
        ({"renamed": {"drafts": "input"}}, "renames `drafts`, which it does not take"),
        ({"order": ("draft",)}, "orders other fields than it takes"),
        ({"order": ("draft", "output_format", "formats")}, "orders other fields than it takes"),
    ],
)
def test_a_route_that_names_a_field_its_body_lacks_or_leaves_one_out_is_refused(change, said):
    with pytest.raises(ValueError, match=f"^/api/draft/evidence {said}"):
        page_views.write_view(dataclasses.replace(ROUTES["/api/draft/evidence"], **change))


@pytest.mark.parametrize("path", [path for path, view in VIEWS.items() if view["files"]])
def test_each_file_a_view_offers_is_a_key_of_its_payload(path):
    view = VIEWS[path]
    shown = [key for key in view["files"] if key not in view["unprinted"]]
    assert [key for key in shown if not _key_in(view["leaf"], key)] == []


@pytest.mark.parametrize("path", [path for path, view in VIEWS.items() if view["beside"]])
def test_a_button_beside_a_read_view_needs_only_values_that_view_holds(path):
    body = ROUTES[path].body.model_fields
    required = {name for name, field in body.items() if field.is_required()}
    assert required <= set(READS[VIEWS[path]["leaf"]]["fields"])


def test_the_key_check_finds_a_key_no_payload_has():
    assert not _key_in("draft render", "outputs")
    assert not _key_in("figure look", "look.nowhere")
    assert _key_in("figure look", "page.png")


def test_the_redline_names_the_keys_its_command_does_not_print():
    redline = VIEWS["/api/draft/diff/redline"]
    assert redline["unprinted"] == ["report_file", "redline"]
    assert redline["files"] == ["redline", "report_file"]


def test_a_view_asks_first_exactly_when_its_route_is_tier_4():
    assert {path for path, view in VIEWS.items() if view["confirm"]} == {
        path for path, route in ROUTES.items() if rows.BY_NUMBER[route.row].tier == 4
    } - NO_FORM
