import importlib
import pkgutil

import pytest

import chitragupta.webapp._routes as routes_package
from chitragupta.core.draft.dossier._archive import build_dossier_export
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from chitragupta.webapp._routes import _authored, draft_text
from chitragupta.webapp._routes._authored import AuthoredRoute
from tests.webapp._tree import tree_state
from tests.webapp.authored import SURVEY, TRUST, confirm, HEADERS

WRITES_THE_DRAFT = {
    "/api/draft/dossier/apply-renames",
    "/api/draft/references",
    "/api/draft/dossier/rollback/force",
    "/api/draft/dossier/restore/force",
    "/api/draft/style/fix",
}
NOT_YET_REFUSED = {"/api/draft/style/fix"}


class _Binder:
    def __init__(self, binding):
        self._binding = binding

    def state(self):
        return self._binding


class _Session:
    def __init__(self, running, binding):
        self.running = running
        self.binder = _Binder(binding)


def _bind(client, monkeypatch, running, draft=SURVEY):
    sessions = client.app.app.state.sessions
    monkeypatch.setattr(sessions, "_all", [_Session(running, {"draft": draft})])


def _bodies(project):
    build_dossier_snapshot(str(project / SURVEY), "sent")
    archive = build_dossier_export(["dt-overview/survey"])["archive"].rsplit("/", 1)[-1]
    return {
        "/api/draft/references": {"draft": SURVEY},
        "/api/draft/dossier/apply-renames": {"draft": SURVEY},
        "/api/draft/dossier/prune/apply": {"draft": SURVEY},
        "/api/draft/dossier/rollback/force": {"draft": SURVEY, "version": "sent"},
        "/api/draft/dossier/restore/force": {"archive": archive},
    }


ROUTES = (
    "/api/draft/references",
    "/api/draft/dossier/apply-renames",
    "/api/draft/dossier/prune/apply",
    "/api/draft/dossier/rollback/force",
    "/api/draft/dossier/restore/force",
)


def _send(client, route, body):
    expect = confirm(client, route, body).json()["expect"]
    return client.post(route, json={**body, "expect": expect}, headers=HEADERS)


@pytest.mark.parametrize("route", ROUTES)
def test_a_running_bound_turn_refuses_the_write_and_nothing_is_written(
    project, client, monkeypatch, route
):
    body = _bodies(project)[route]
    _bind(client, monkeypatch, running=True)
    before = tree_state(project)
    answer = _send(client, route, body)
    assert answer.status_code == 409, answer.text
    assert answer.json()["refusal"]["message"] == _authored.WRITING
    assert tree_state(project) == before


@pytest.mark.parametrize("route", ROUTES)
def test_a_bound_session_between_turns_does_not_refuse_the_write(
    project, client, monkeypatch, route
):
    body = _bodies(project)[route]
    _bind(client, monkeypatch, running=False)
    assert _send(client, route, body).status_code == 200


def test_a_turn_running_on_another_draft_does_not_refuse_the_write(project, client, monkeypatch):
    _bind(client, monkeypatch, running=True, draft=TRUST)
    assert _send(client, "/api/draft/references", {"draft": SURVEY}).status_code == 200


def test_the_refusal_is_the_saves_own_words():
    assert draft_text.WRITING is _authored.WRITING


def _authored_routes():
    found = {}
    for module in pkgutil.iter_modules(routes_package.__path__):
        home = importlib.import_module(f"{routes_package.__name__}.{module.name}")
        for route in getattr(home, "ROUTES", ()):
            if isinstance(route, AuthoredRoute):
                found[route.path] = route
    return found


def test_every_authored_route_that_writes_a_draft_names_it_for_the_refusal():
    routes = _authored_routes()
    assert WRITES_THE_DRAFT <= set(routes)
    named = {
        path
        for path, route in routes.items()
        if route.snapshot is not _authored._none or route.gate is not _authored._none
    }
    assert WRITES_THE_DRAFT - named == NOT_YET_REFUSED


def test_every_authored_route_is_one_the_census_has_read(client):
    assert set(client.app.app.state.authored) == set(_authored_routes())
    assert len(_authored_routes()) == 42
