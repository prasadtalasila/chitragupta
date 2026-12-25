import importlib
import pkgutil
import re
from pathlib import Path

import pytest

import chitragupta.webapp._routes as routes_package
from chitragupta.core.draft.dossier._archive import build_dossier_export
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from chitragupta.webapp._routes import _authored, draft_text
from chitragupta.webapp._routes._authored import AuthoredRoute
from tests.conftest import REPO_ROOT
from tests.webapp._tree import tree_state
from tests.webapp.authored import SURVEY, TRUST, confirm, HEADERS

WRITES_THE_DRAFT = {
    "/api/draft/dossier/apply-renames",
    "/api/draft/references",
    "/api/draft/dossier/rollback/force",
    "/api/draft/dossier/restore/force",
    "/api/draft/style/fix",
}
LEAVES_THE_DRAFT_ALONE = {
    "/api/draft/spec/init",
    "/api/draft/spec/write",
    "/api/draft/spec/seed",
    "/api/draft/spec/sign",
    "/api/draft/unit/accept",
    "/api/draft/unit/accept-many",
    "/api/draft/dossier/declare-author",
    "/api/draft/dossier/init",
    "/api/draft/dossier/mark-revision",
    "/api/draft/dossier/snapshot",
    "/api/draft/dossier/stamp",
    "/api/draft/dossier/skeleton",
    "/api/draft/dossier/set-language",
    "/api/draft/dossier/acronyms-suggest/apply",
    "/api/draft/dossier/init/outline",
    "/api/draft/dossier/init/draft",
    "/api/draft/dossier/figure-conventions",
    "/api/draft/tldr/write",
    "/api/review/agenda/accept",
    "/api/review/agenda/unaccept",
    "/api/review/coverage/reject",
    "/api/review/coverage/unreject",
    "/api/figure/sync/write",
    "/api/figure/new",
    "/api/draft/retrieve/search/log",
    "/api/draft/retrieve/evidence/log",
    "/api/draft/dossier/points/settle",
    "/api/draft/dossier/stage",
    "/api/draft/dossier/init/skeleton",
    "/api/draft/dossier/rename-heading/apply",
    "/api/draft/dossier/drop-pick/apply",
    "/api/draft/dossier/init/style",
    "/api/draft/style-notes/write",
    "/api/draft/style/dismiss",
    "/api/draft/style/restore",
}


class _Binder:
    def __init__(self, binding):
        self._binding = binding

    def state(self):
        return self._binding


class _Session:
    def __init__(self, working, binding):
        self.working = working
        self.binder = _Binder(binding)


def _bind(client, monkeypatch, working, draft=SURVEY):
    sessions = client.app.app.state.sessions
    monkeypatch.setattr(sessions, "_all", [_Session(working, {"draft": draft})])


def _bodies(project):
    build_dossier_snapshot(str(project / SURVEY), "sent")
    archive = build_dossier_export(["dt-overview/survey"])["archive"].rsplit("/", 1)[-1]
    return {
        "/api/draft/references": {"draft": SURVEY},
        "/api/draft/dossier/apply-renames": {"draft": SURVEY},
        "/api/draft/dossier/prune/apply": {"draft": SURVEY},
        "/api/draft/dossier/rollback/force": {"draft": SURVEY, "version": "sent"},
        "/api/draft/dossier/restore/force": {"archive": archive},
        "/api/draft/style/fix": {"draft": SURVEY, "id": "s1"},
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


@pytest.mark.parametrize("route", (*ROUTES, "/api/draft/style/fix"))
def test_a_working_bound_agent_refuses_the_write_and_nothing_is_written(
    project, client, monkeypatch, route
):
    body = _bodies(project)[route]
    _bind(client, monkeypatch, working=True)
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
    _bind(client, monkeypatch, working=False)
    assert _send(client, route, body).status_code == 200


def test_a_turn_running_on_another_draft_does_not_refuse_the_write(project, client, monkeypatch):
    _bind(client, monkeypatch, working=True, draft=TRUST)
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


def _names_a_draft(route):
    return any(
        drafts is not _authored._none for drafts in (route.snapshot, route.gate, route.writes)
    )


def test_every_authored_route_names_the_drafts_it_writes_or_leaves_every_draft_alone():
    routes = _authored_routes()
    named = {path for path, route in routes.items() if _names_a_draft(route)}
    assert WRITES_THE_DRAFT <= named
    assert named.isdisjoint(LEAVES_THE_DRAFT_ALONE)
    assert named | LEAVES_THE_DRAFT_ALONE == set(routes)


def test_every_authored_route_is_one_the_census_has_read(client):
    assert set(client.app.app.state.authored) == set(_authored_routes())
    assert len(_authored_routes()) == 42


def test_no_route_asks_whether_a_turn_runs_instead_of_whether_the_agent_works():
    folder = Path(routes_package.__path__[0])
    found = [p.name for p in folder.glob("*.py") if re.search(r"\.running\b", p.read_text("utf-8"))]
    assert found == []


def test_the_carry_dialog_shows_the_refusals_own_words():
    labels = (REPO_ROOT / "frontend" / "src" / "carry" / "labels.ts").read_text("utf-8")
    assert f'export const WRITING = "{_authored.WRITING}";' in labels
