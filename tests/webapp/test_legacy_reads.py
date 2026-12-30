import dataclasses
import os

import pytest
from fastapi.testclient import TestClient

from chitragupta.core import results
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import legacy_reads
from tests.webapp import _spare_builders as builders
from tests.webapp.conftest import AUTH, PORT, TOKEN

SEARCH = "/api/draft/retrieve/search"
TLDR = "/api/draft/tldr/show"
FIGURES = "/api/draft/figures"
LIST = "/api/draft/dossier/list"
OUTLINE = "/api/draft/dossier/outline"
SYNTHESIS = "/api/review/synthesis"
SPEC_STATUS = "/api/draft/spec/status"
SPEC_SHOW = "/api/draft/spec/show"
UNIT_STATUS = "/api/draft/unit/status"
BOOK_STATUS = "/api/draft/book/status"

DRAFT = "content/drafts/a.md"
BOOK = "content/drafts/b"
GOOD = {
    SEARCH: {"q": "twin"},
    TLDR: {"citekey": "k"},
    FIGURES: {"citekey": "k"},
    LIST: {},
    OUTLINE: {"draft": DRAFT},
    SYNTHESIS: {"draft": DRAFT},
    SPEC_STATUS: {"book": BOOK},
    SPEC_SHOW: {"book": BOOK},
    UNIT_STATUS: {"book": BOOK},
    BOOK_STATUS: {"book": BOOK},
}
IGNORING = {SEARCH, TLDR, FIGURES, LIST}
REFUSING = sorted(set(GOOD) - IGNORING)


def _get(client, path, params):
    return client.get(path, params=params, headers=AUTH)


def _detail(client, path, params):
    response = _get(client, path, params)
    assert response.status_code == 422
    return response.json()["detail"]


def test_no_new_route_joins_the_ones_that_were_there_before_the_rows():
    assert {route.path for route in legacy_reads.ROUTES} == set(GOOD)
    assert {route.path for route in legacy_reads.ROUTES if route.ignores_unknown} == IGNORING


@pytest.mark.parametrize("path", sorted(IGNORING))
def test_an_unknown_key_is_ignored_where_it_always_was(legacy_threads, path):
    client, seen = legacy_threads
    assert _get(client, path, {**GOOD[path], "write": "true"}).json() == {}
    assert len(seen) == 1


@pytest.mark.parametrize("path", REFUSING)
def test_an_unknown_key_is_refused_before_the_path_is_looked_at(client, no_core_call, path):
    (name,) = GOOD[path]
    found = _detail(client, path, {name: "../x", "write": "true"})
    assert found == "`write` is not a parameter of this route."


@pytest.mark.parametrize("path", [path for path in REFUSING if path != SPEC_STATUS])
def test_a_missing_value_is_said_before_an_unknown_key_in_fastapis_words(
    client, no_core_call, path
):
    (name,) = GOOD[path]
    assert _detail(client, path, {"write": "true"}) == [
        {"type": "missing", "loc": ["query", name], "msg": "Field required", "input": None}
    ]


@pytest.mark.parametrize("path", REFUSING)
def test_an_empty_value_keeps_fastapis_context(client, no_core_call, path):
    (name,) = GOOD[path]
    (error,) = _detail(client, path, {name: ""})
    assert (error["type"], error["loc"]) == ("string_too_short", ["query", name])
    assert error["ctx"] == {"min_length": 1}


@pytest.mark.parametrize(
    "path, value, said",
    [
        (OUTLINE, "../x.md", "is not a path under `content/drafts/`."),
        (OUTLINE, "content\\drafts\\a.md", "is not a path under `content/drafts/`."),
        (
            OUTLINE,
            "content/drafts/a.txt",
            "is not a draft: a draft's name ends in `.md` or `.tex`.",
        ),
        (SYNTHESIS, "config.toml", "is not a path under `content/drafts/`."),
        (SPEC_STATUS, "papers", "is not a book under `content/drafts/`."),
        (SPEC_SHOW, "/etc", "is not a book under `content/drafts/`."),
        (UNIT_STATUS, "content\\drafts\\b", "is not a book under `content/drafts/`."),
        (BOOK_STATUS, "content/drafts/../b", "has an empty, `.` or `..` part."),
    ],
)
def test_a_path_that_names_no_draft_or_book_is_a_422_saying_so(
    client, no_core_call, path, value, said
):
    (name,) = GOOD[path]
    assert _detail(client, path, {name: value}) == f"`{value}` {said}"


@pytest.mark.parametrize("path", sorted(set(GOOD) - {LIST}))
def test_the_last_of_two_values_is_taken(legacy_threads, path):
    client, seen = legacy_threads
    ((name, value),) = GOOD[path].items()
    assert _get(client, path, [(name, ""), (name, value)]).json() == {}
    assert _get(client, path, [(name, value), (name, "")]).status_code == 422
    assert len(seen) == 1


def test_a_legacy_route_of_a_slow_verb_runs_in_a_process_of_its_own(
    app_dir, sessions, monkeypatch, tmp_path
):
    gate = tmp_path / "gate"
    gate.write_text("go", encoding="utf-8")
    monkeypatch.setitem(results.REGISTRY, "review support", [builders.held])
    routes = tuple(
        dataclasses.replace(route, builder=builders.held, arguments=lambda _: {"gate": str(gate)})
        for route in legacy_reads.ROUTES
    )
    monkeypatch.setattr(legacy_reads, "ROUTES", routes)
    app = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}") as client:
        answer = _get(client, UNIT_STATUS, GOOD[UNIT_STATUS]).json()
    assert answer["pid"] != os.getpid()
