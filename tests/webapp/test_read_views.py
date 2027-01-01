import dataclasses
import inspect
import json
import typing
from pathlib import Path
from typing import Annotated

import pytest
from fastapi import Query
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from chitragupta.core.policy.rows import ROWS
from chitragupta.core.doctor import build_doctor
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.draft.style.check import build_style
from chitragupta.core.refusals import OutsideProject
from chitragupta.core.review.uncited_prose import build_uncited
from chitragupta.webapp import _executor
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import (
    citation_reads,
    draft_reads,
    legacy_reads,
    page_views,
    paper_pdf_reads,
    project_reads,
    review_reads,
    topic_reads,
)
from chitragupta.webapp._routes.hand_reads import HandRoute
from tests.conftest import REPO_ROOT
from tests.webapp.conftest import AUTH, PORT, TOKEN, idle_sessions, make_app_dir

SPECS = REPO_ROOT / "assets" / "schemas"
NO_VIEW = {
    "/api/status": "the server's own state, which no CLI leaf prints",
    "/api/paper": "`draft paper`'s passages without the envelope, which the paper pane reads",
    "/api/paper/figure": "an image a paper's figure index names, which no CLI leaf prints",
    "/api/paper/pdf": "a paper's PDF, whose path `corpus pdf` prints",
    "/api/output": "a file a write route produced, which no CLI leaf prints",
    "/api/jobs/current": "the server's own job state, which no CLI leaf prints",
    "/api/jobs/{job_id}/events": "a running job's stream, the lines its CLI child prints",
    "/api/draft/dossier/pick-targets": "`draft dossier pick`'s targets, which the Pick popover reads",
    "/api/draft/text": "one draft's text for the editor, which no CLI leaf prints",
    "/api/draft/dossier/file": "one dossier file's text for the editor, which no CLI leaf prints",
    "/api/draft/dossier/files": "a dossier's file list for its page, which no CLI leaf prints",
    "/api/draft/figure": "an image a draft references, which no CLI leaf prints",
    "/api/review/files": "the paths of a draft's review reports, which no CLI leaf prints",
    "/api/review/index": "each draft's count of review reports, which no CLI leaf prints",
    "/api/draft/rendered": "a draft's rendered files and their age, which no CLI leaf prints",
    "/api/draft/rendered/markdown": "a rendered Markdown file for the viewer, not a CLI leaf",
    "/api/corpus/discover/graph": "the whole topic graph, which no CLI leaf prints",
    "/api/draft/carry/targets": "the drafts a carry could go into, which the Carry dialog reads",
    "/api/draft/query/run": "`draft query run`, which the Query page draws its own form for",
    "/api/draft/query/state": "whether semantic search works, which no CLI leaf prints",
    "/api/draft/actions/list": "`draft actions list`, which the selection menu reads",
    "/api/draft/preferences/list": "`draft preferences list`, which the Style cards read",
    "/api/draft/query/list": "`draft query list`, which the Query page's Saved tab reads",
    "/api/draft/query/show": "`draft query show`, which the Query page's Saved tab opens",
    "/api/draft/carry/list": "the carry records in a draft's dossier, which no CLI leaf prints",
}
ROUTES = {
    route.path: route
    for module in (
        draft_reads,
        review_reads,
        project_reads,
        topic_reads,
        citation_reads,
        paper_pdf_reads,
        legacy_reads,
    )
    for route in module.ROUTES
}
READ_ROUTES = page_views.read_routes()
VIEWS = {route.path: page_views.read_view(route) for route in READ_ROUTES}
LEGACY = {route.path for route in legacy_reads.ROUTES}
PATHLESS = {
    "/api/draft/retrieve/evidence",
    "/api/review/verbatim/locate",
    "/api/corpus/topics",
    "/api/corpus/discover",
    "/api/corpus/citations",
    "/api/corpus/pdf",
    "/api/draft/paper",
    "/api/draft/dossier/discover",
    "/api/review/activity",
    "/api/doctor",
    "/api/draft/style-notes/show",
    "/api/draft/style/words",
    "/api/draft/tokens/show",
    "/api/profile/card/list",
    "/api/profile/card/show",
    "/api/profile/card/check",
    "/api/draft/retrieve/search",
    "/api/draft/tldr/show",
    "/api/draft/figures",
    "/api/draft/dossier/list",
}
CARD_NAMES = {"name": "a-card", "card": "a-card"}
LONG = "x" * 513
OUTSIDE = "../outside"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    base = tmp_path_factory.mktemp("views")
    return build_app(
        port=PORT, token=TOKEN, static_dir=make_app_dir(base / "app"), sessions=idle_sessions(base)
    )


def _gets(app):
    return {
        route.path: route
        for route in app.app.routes
        if isinstance(route, APIRoute) and "GET" in route.methods
    }


def _fields(route) -> dict[str, object]:
    if route.path in ROUTES:
        return {n: f.annotation for n, f in route.query.model_fields.items()}
    params = APIRoute(route.path, route.endpoint).dependant.query_params
    return {param.alias: param.field_info.annotation for param in params}


def _required(route) -> set[str]:
    if route.path in ROUTES:
        return {n for n, f in route.query.model_fields.items() if f.is_required()}
    params = APIRoute(route.path, route.endpoint).dependant.query_params
    return {param.alias for param in params if param.field_info.is_required()}


def _choices(annotation) -> list | None:
    for each in (annotation, *typing.get_args(annotation)):
        if typing.get_origin(each) is typing.Literal:
            return sorted(typing.get_args(each))
    return None


def _repeats(annotation) -> bool:
    return any(
        typing.get_origin(each) in (list, tuple)
        for each in (annotation, *typing.get_args(annotation))
    )


def _spec(leaf: str) -> dict[str, dict]:
    found = json.loads((SPECS / f"{leaf.replace(' ', '/')}.params.json").read_text("utf-8"))
    assert found["leaf"] == leaf
    return {param["dest"]: param for param in found["parameters"]}


def _writes(leaf: str) -> set[str]:
    return {
        name
        for row in ROWS
        if row.verb == leaf and row.tier != 1 and not row.base
        for name in (*row.when, *row.when_any)
    }


def _field_problems(route, fields: dict[str, object], required: set[str]) -> list[str]:
    view = page_views.read_view(route)
    leaf, spec, problems = view["leaf"], _spec(view["leaf"]), []
    for name, dest in view["fields"].items():
        if dest not in spec:
            problems.append(f"{route.path}: `{name}` is no parameter of `{leaf}`")
        elif _choices(fields[name]) not in (None, sorted(spec[dest]["choices"] or ())):
            problems.append(f"{route.path}: `{name}` offers other choices than `{leaf}`")
        if {name, dest} & _writes(leaf):
            problems.append(f"{route.path}: `{name}` selects a write row of `{leaf}`")
        problems += _single_problems(view, name, spec.get(dest), fields[name])
        problems += _optional_problems(view, name, spec.get(dest), name in required)
    return problems


def _optional_problems(view: dict, name: str, parameter, route_requires: bool) -> list[str]:
    left_out = parameter is not None and parameter["required"] and not route_requires
    if left_out and name not in view["optional"]:
        return [f"{view['path']}: `{name}` may be left out; name it in `optional`"]
    if name in view["optional"] and not left_out:
        return [f"{view['path']}: `{name}` is not optional"]
    return []


def _single_problems(view: dict, name: str, parameter, annotation) -> list[str]:
    once = parameter is not None and parameter["many"] and not _repeats(annotation)
    if once and name not in view["single"]:
        return [f"{view['path']}: `{name}` takes one value; name it in `single`"]
    if name in view["single"] and not once:
        return [f"{view['path']}: `{name}` is not single"]
    return []


def disagreements(routes, gets) -> list[str]:
    problems = [
        f"{p}: a GET with no view" for p in set(gets) - {r.path for r in routes} - set(NO_VIEW)
    ]
    for route in routes:
        if route.path not in gets:
            problems.append(f"{route.path}: no such GET route")
            continue
        problems += _field_problems(route, _fields(route), _required(route))
        only = page_views.read_view(route)["only"]
        problems += [f"{route.path}: `{n}` has no reason" for n, why in only.items() if not why]
    return problems


def test_every_view_agrees_with_its_route_its_spec_and_the_tier_table(app):
    assert disagreements(READ_ROUTES, _gets(app)) == []


def test_only_the_gate_has_a_field_its_leaf_lacks():
    assert {path: set(view["only"]) for path, view in VIEWS.items() if view["only"]} == {
        "/api/draft/gate": {"book"}
    }


def test_only_the_gate_takes_one_value_where_its_leaf_takes_many():
    assert {path: view["single"] for path, view in VIEWS.items() if view["single"]} == {
        "/api/draft/gate": ["draft"]
    }


def test_only_the_gate_lets_a_required_field_be_left_out():
    assert {path: view["optional"] for path, view in VIEWS.items() if view["optional"]} == {
        "/api/draft/gate": ["draft"]
    }


def test_each_view_is_one_route_and_one_leaf():
    assert len(VIEWS) == len(READ_ROUTES)


def test_a_route_that_renames_a_field_it_does_not_take_is_refused():
    route = dataclasses.replace(ROUTES["/api/draft/style"], renamed={"draft": "draft"})
    with pytest.raises(ValueError, match="^/api/draft/style renames `draft`, which it does not"):
        page_views.read_view(route)


def _planted(path: str, **change) -> tuple:
    return tuple(dataclasses.replace(r, **change) if r.path == path else r for r in READ_ROUTES)


async def _many_drafts(drafts: Annotated[list[str], Query()], language: str | None = None):
    pass


async def _writing(write: bool = False):
    pass


async def _nothing():
    pass


STYLE = {"endpoint": _many_drafts, "builder": build_style, "renamed": {"drafts": "draft"}}


def _hand_style(**change) -> tuple:
    style = HandRoute("/api/draft/style-by-hand", **STYLE, **change)
    return (*READ_ROUTES, style)


@pytest.mark.parametrize(
    "routes, problem",
    [
        (_planted("/api/draft/style", renamed=None), "`drafts` is no parameter of `draft style`"),
        (
            _planted("/api/review/synthesis", builder=build_uncited),
            "`unit` is no parameter of `review uncited`",
        ),
        (_planted("/api/draft/gate", only={"book": ""}), "`book` has no reason"),
        (_planted("/api/draft/gate", only={}), "`book` is no parameter of `draft gate`"),
        (_planted("/api/draft/gate", single=()), "`draft` takes one value"),
        (_hand_style(single=("drafts",)), "`drafts` is not single"),
        (_planted("/api/corpus/ledger", single=("find",)), "`find` is not single"),
        (_planted("/api/draft/gate", optional=()), "`draft` may be left out"),
        (_hand_style(optional=("drafts",)), "`drafts` is not optional"),
        (READ_ROUTES[1:], "a GET with no view"),
        (
            (*READ_ROUTES, HandRoute("/api/nowhere", _nothing, build_doctor)),
            "/api/nowhere: no such GET route",
        ),
    ],
)
def test_the_agreement_check_finds_a_planted_disagreement(app, routes, problem):
    by_hand = {route.path: route for route in routes if route.path.endswith("-by-hand")}
    gets = {**_gets(app), **by_hand}
    assert any(problem in found for found in disagreements(routes, gets))


def test_the_agreement_check_finds_a_literal_unlike_the_specs_choices():
    route = ROUTES["/api/review/synthesis"]
    fields = {**_fields(route), "unit": typing.Literal["paragraph"] | None}
    assert _field_problems(route, fields, _required(route)) == [
        "/api/review/synthesis: `unit` offers other choices than `review synthesis`"
    ]


def test_the_agreement_check_finds_a_field_selecting_a_write_row():
    route = HandRoute("/api/draft/sections-by-hand", _writing, build_dossier_sections)
    assert "`write` selects a write row" in " ".join(_field_problems(route, {"write": bool}, set()))


def _value(annotation):
    choices = _choices(annotation)
    if choices:
        return choices[0]
    if typing.get_origin(annotation) is tuple:
        return ("content/drafts/a.md",)
    return {bool: False, int: 1}.get(annotation, "content/drafts/a.md")


def _model(route, **values):
    fields = route.query.model_fields
    found = {
        n: CARD_NAMES.get(n) or _value(f.annotation) for n, f in fields.items() if f.is_required()
    }
    return route.query.model_validate({**found, **values})


def _paths_of(path: str) -> list[str]:
    view = VIEWS[path]
    spec = _spec(view["leaf"])
    return [name for name, dest in view["fields"].items() if spec[dest]["kind"] == "path"]


@pytest.mark.parametrize("path", sorted(ROUTES))
def test_every_route_builds_arguments_its_builder_binds(root, path):
    route = ROUTES[path]
    arguments = route.arguments(_model(route))
    inspect.signature(route.builder).bind(**arguments)


PATH_FIELDS = [(path, name) for path in sorted(ROUTES) for name in _paths_of(path)]


@pytest.mark.parametrize("path, name", PATH_FIELDS)
def test_every_path_field_is_confined_to_the_project(root, path, name):
    route = ROUTES[path]
    many = typing.get_origin(route.query.model_fields[name].annotation) is tuple
    model = _model(route, **{name: (OUTSIDE,) if many else OUTSIDE})
    with pytest.raises(OutsideProject, match=f"^`{name}` resolves outside the project.$"):
        route.arguments(model)


def test_the_routes_path_fields_are_the_ones_their_specs_call_paths():
    assert {path for path, _ in PATH_FIELDS} == set(ROUTES) - PATHLESS


@pytest.fixture
def client(app, monkeypatch):
    async def never(*args, **kwargs):
        raise AssertionError(f"the core ran: {args!r}")

    monkeypatch.setattr(_executor, "call", never)
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}") as found:
        yield found


REFUSED_KEYS = [
    *((path, "write") for path in sorted(set(ROUTES) - LEGACY)),
    ("/api/draft/dossier/sections", "write"),
    ("/api/draft/dossier/acronyms-suggest", "apply"),
    ("/api/draft/retrieve/evidence", "log"),
    ("/api/draft/retrieve/evidence", "origin"),
    ("/api/draft/dossier/versions", "formats"),
    ("/api/draft/style", "draft"),
    ("/api/review/coverage", "formats"),
    ("/api/review/verbatim/scan", "formats"),
    ("/api/review/provenance", "formats"),
    ("/api/review/agenda", "accept"),
    ("/api/review/agenda", "baseline"),
    ("/api/review/digest", "baseline"),
    ("/api/figure/sync/check", "check"),
    ("/api/doctor", "root"),
]


@pytest.mark.parametrize("path, key", REFUSED_KEYS)
def test_an_undeclared_key_is_refused_before_the_core(client, path, key):
    response = client.get(path, params={key: "true"}, headers=AUTH)
    assert response.status_code == 422
    assert response.json() == {"detail": f"`{key}` is not a parameter of this route."}


TOO_LONG = [
    ("/api/draft/dossier/versions", {"draft": LONG}),
    ("/api/draft/dossier/brief", {"draft": "d", "section": LONG}),
    ("/api/draft/retrieve/evidence", {"query": LONG, "citekey": "k"}),
    ("/api/draft/style", {"drafts": ["d", LONG]}),
    ("/api/draft/dossier/brief", {"draft": "d", "citekeys": ["k"] * 65}),
    ("/api/draft/style", {"drafts": ["d"] * 65}),
    ("/api/draft/unit/contract", {"book": "b", "unit": "u", "sources": ["k"] * 65}),
    ("/api/draft/style", {}),
    ("/api/draft/style", {"drafts": [""]}),
    ("/api/draft/retrieve/evidence", {"query": "q", "citekey": "k", "chars": "20001"}),
    ("/api/draft/retrieve/evidence", {"query": "q", "citekey": "k", "chars": "0"}),
    ("/api/draft/retrieve/evidence", {"query": "q", "citekey": "k", "windows": "10001"}),
    ("/api/draft/retrieve/evidence", {"query": "q", "citekey": "k", "windows": "many"}),
    ("/api/draft/dossier/sections", {"draft": "d", "citekeys": "perhaps"}),
    ("/api/draft/registry/excerpt", {"book": "b"}),
    ("/api/review/coverage", {"draft": "d", "queries": [""]}),
    ("/api/review/coverage", {"draft": "d", "queries": ["q"] * 65}),
    ("/api/review/coverage", {"draft": "d", "queries": ["q"], "k": "10001"}),
    ("/api/review/verbatim/locate", {"citekey": "k"}),
    ("/api/review/verbatim/overlap", {"draft": "d", "citekey": "k", "n": "0"}),
    ("/api/review/verbatim/scan", {"draft": "d", "gap": "-1"}),
    ("/api/review/verbatim/scan", {"draft": "d", "min_run": "0"}),
    ("/api/review/verbatim/scan", {"draft": "d", "limit": "0"}),
    ("/api/review/verbatim/recheck", {"draft": "d"}),
    ("/api/review/uncited", {"draft": "d", "genre": "novel"}),
    ("/api/figure/check", {"figure": "f", "page": "a4"}),
    ("/api/figure/check", {"figure": "f", "layout": "spiral"}),
    *(
        ("/api/figure/check", {"figure": "f", "width": w})
        for w in ("0", "-1", "nan", "inf", "10001")
    ),
    ("/api/figure/sync/check", {"paths": ["p"] * 65}),
    ("/api/corpus/topics", {"topic": LONG}),
    ("/api/corpus/citations", {"filter": ["year:2020"] * 201}),
    ("/api/corpus/citations", {"filter": ["year:2020", ""]}),
    ("/api/corpus/citations", {"filter": LONG}),
    ("/api/corpus/citations", {"find": LONG}),
    ("/api/corpus/citations", {"missing": "perhaps"}),
    ("/api/draft/paper", {"citekey": "k", "page": "1", "at": ["1,2"] * 201}),
    ("/api/draft/paper", {"citekey": "k", "page": "1", "at": "1,2", "words": LONG}),
    ("/api/draft/paper", {"citekey": "k", "page": "0"}),
]


@pytest.mark.parametrize("path, params", TOO_LONG)
def test_a_value_out_of_bounds_is_422_naming_its_field_before_the_core(client, path, params):
    response = client.get(path, params=params, headers=AUTH)
    assert response.status_code == 422
    (error, *_) = response.json()["detail"]
    assert error["loc"][0] == "query"


@pytest.mark.parametrize(
    "path, params",
    [
        ("/api/review/support", {"draft": ["d", "e"]}),
        ("/api/review/coverage", {"draft": ["d", "e"], "queries": ["q", "r"]}),
    ],
)
def test_a_single_value_given_twice_is_422_naming_it(client, path, params):
    response = client.get(path, params=params, headers=AUTH)
    assert response.status_code == 422
    assert response.json()["detail"] == [
        {"type": "repeated", "loc": ["query", "draft"], "msg": "Give this once.", "input": None}
    ]


def test_a_path_outside_the_project_is_403_before_the_core(client, root):
    response = client.get("/api/draft/style", params={"drafts": [OUTSIDE]}, headers=AUTH)
    assert response.status_code == 403
    assert response.json() == {
        "refusal": {
            "reason": "outside_project",
            "message": "`drafts` resolves outside the project.",
            "exit_code": 1,
        }
    }


REVIEW_DRAFT_ROUTES = [
    r
    for r in review_reads.ROUTES
    if "draft" in r.query.model_fields and r.path != "/api/review/activity"
]
SAMPLE = {
    "draft": "content/drafts/a.md",
    "baseline": "b.json",
    "citekey": "k",
    "queries": ("q",),
    "card": "a-card",
}


@pytest.mark.parametrize("route", REVIEW_DRAFT_ROUTES, ids=lambda route: route.path)
def test_a_review_route_hands_its_builder_the_draft_as_a_path_as_the_cli_does(root, route):
    fields = route.query.model_fields
    model = route.query.model_validate({k: v for k, v in SAMPLE.items() if k in fields})
    assert isinstance(route.arguments(model)["draft"], Path)
