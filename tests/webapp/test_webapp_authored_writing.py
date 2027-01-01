import importlib
import json
import pkgutil
import re
from pathlib import Path

import pytest

import chitragupta.webapp._routes as routes_package
from chitragupta.core.journal import _steps
from chitragupta.core.draft.dossier.archive import build_dossier_export
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from chitragupta.webapp._routes import _authored
from chitragupta.webapp._routes._authored import AuthoredRoute
from tests.conftest import REPO_ROOT
from tests.webapp._tree import tree_state
from tests.webapp.authored import (
    BOOK,
    HEADERS,
    SURVEY,
    TRUST,
    TUTORIAL,
    UNIT_DRAFT,
    confirm,
    confirmed,
)

WRITES_THE_DRAFT = {
    "/api/draft/dossier/apply-renames",
    "/api/draft/references",
    "/api/draft/dossier/rollback/force",
    "/api/draft/dossier/restore/force",
    "/api/draft/style/fix",
}
WRITES_ITS_FILES = {
    "/api/draft/spec/seed",
    "/api/draft/dossier/init",
    "/api/draft/dossier/init/outline",
    "/api/draft/dossier/init/draft",
    "/api/draft/dossier/init/skeleton",
    "/api/draft/dossier/init/style",
    "/api/draft/dossier/figure-conventions",
    "/api/draft/dossier/mark-revision",
    "/api/draft/dossier/snapshot",
    "/api/draft/dossier/stamp",
    "/api/draft/dossier/skeleton",
    "/api/draft/dossier/set-language",
    "/api/draft/dossier/set-card",
    "/api/draft/dossier/points/settle",
    "/api/draft/dossier/stage",
    "/api/draft/dossier/rename-heading/apply",
    "/api/draft/dossier/drop-pick/apply",
    "/api/review/coverage/reject",
    "/api/review/coverage/unreject",
    "/api/draft/style/dismiss",
    "/api/draft/style/restore",
    "/api/figure/sync/write",
    "/api/figure/new",
    "/api/review/reader/knows",
    "/api/review/reader/forgets",
}
LEAVES_THE_DRAFT_ALONE = {
    "/api/profile/card/copy",
    "/api/profile/card/delete",
    "/api/draft/spec/init",
    "/api/draft/spec/write",
    "/api/draft/spec/sign",
    "/api/draft/unit/accept",
    "/api/draft/unit/accept-many",
    "/api/draft/dossier/declare-author",
    "/api/draft/dossier/acronyms-suggest/apply",
    "/api/draft/tldr/write",
    "/api/review/agenda/accept",
    "/api/review/agenda/unaccept",
    "/api/draft/retrieve/search/log",
    "/api/draft/retrieve/evidence/log",
    "/api/draft/style-notes/write",
    "/api/draft/style/add-word",
    "/api/draft/style/remove-word",
}
FIGURES = "content/drafts/dt-overview/figures"
ZERO = "0" * 64
KEY = "sample_dt_sync_2023"
ITS_FILES = {
    "/api/draft/spec/seed": ({"book": BOOK, "genre": "textbook-chapter"}, UNIT_DRAFT),
    "/api/draft/dossier/init": ({"draft": SURVEY, "genre": "survey"}, SURVEY),
    "/api/draft/dossier/init/outline": ({"draft": SURVEY, "genre": "survey"}, SURVEY),
    "/api/draft/dossier/init/draft": (
        {"draft": "content/drafts/dt-overview/new.md", "genre": "survey", "title": "T"},
        "content/drafts/dt-overview/new.md",
    ),
    "/api/draft/dossier/init/skeleton": ({"draft": SURVEY, "genre": "survey"}, SURVEY),
    "/api/draft/dossier/init/style": (
        {"draft": SURVEY, "genre": "survey", "style_from": KEY},
        SURVEY,
    ),
    "/api/draft/dossier/figure-conventions": ({"draft": SURVEY}, SURVEY),
    "/api/draft/dossier/mark-revision": ({"draft": SURVEY}, SURVEY),
    "/api/draft/dossier/snapshot": ({"draft": SURVEY, "label": "x"}, SURVEY),
    "/api/draft/dossier/stamp": ({"draft": SURVEY}, SURVEY),
    "/api/draft/dossier/skeleton": ({"draft": SURVEY}, SURVEY),
    "/api/draft/dossier/set-language": ({"draft": SURVEY, "language": "en-GB"}, SURVEY),
    "/api/draft/dossier/set-card": ({"draft": SURVEY, "card": "ece-me"}, SURVEY),
    "/api/draft/dossier/points/settle": (
        {"draft": SURVEY, "settle": [["0123abcd", "same"]]},
        SURVEY,
    ),
    "/api/draft/dossier/stage": ({"draft": SURVEY, "stage": "skeleton"}, SURVEY),
    "/api/draft/dossier/rename-heading/apply": ({"draft": SURVEY, "old": "A", "new": "B"}, SURVEY),
    "/api/draft/dossier/drop-pick/apply": (
        {"draft": SURVEY, "heading": "A", "citekey": KEY, "digest": "0" * 12},
        SURVEY,
    ),
    "/api/review/coverage/reject": ({"draft": SURVEY, "reject": KEY}, SURVEY),
    "/api/review/coverage/unreject": ({"draft": SURVEY, "unreject": KEY}, SURVEY),
    "/api/draft/style/fix": ({"draft": SURVEY, "id": "s1"}, SURVEY),
    "/api/draft/style/dismiss": ({"draft": SURVEY, "id": "s1.1"}, SURVEY),
    "/api/draft/style/restore": ({"draft": SURVEY, "id": "s1.1"}, SURVEY),
    "/api/figure/sync/write": ({"paths": [f"{FIGURES}/f.tex"]}, TUTORIAL),
    "/api/figure/new": (
        {"figures_dir": FIGURES, "name": "f", "layout": "pipeline"},
        "content/drafts/dt-overview/unwritten.md",
    ),
}


class _Binder:
    def __init__(self, binding):
        self._binding = binding

    def state(self):
        return self._binding


class _Session:
    def __init__(self, working, binding, rolling=False):
        self.working, self.rolling = working, rolling
        self.binder = _Binder(binding)


def _bind(client, monkeypatch, working, draft=SURVEY, rolling=False):
    sessions = client.app.app.state.sessions
    monkeypatch.setattr(sessions, "_all", [_Session(working, {"draft": draft}, rolling)])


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


@pytest.mark.parametrize("route", sorted(ITS_FILES))
def test_a_working_bound_agent_refuses_a_write_to_its_drafts_files(
    project, client, monkeypatch, route
):
    body, bound = ITS_FILES[route]
    _bind(client, monkeypatch, working=True, draft=bound)
    before = tree_state(project)
    answer = client.post(route, json={**body, "expect": ZERO}, headers=HEADERS)
    assert answer.status_code == 409, answer.text
    assert answer.json()["refusal"]["message"] == _authored.WRITING
    assert tree_state(project) == before


@pytest.mark.parametrize("route", ["/api/figure/new", "/api/draft/dossier/stamp"])
def test_an_agent_bound_elsewhere_does_not_refuse_a_write_to_its_drafts_files(
    project, client, monkeypatch, route
):
    _bind(client, monkeypatch, working=True, draft="content/drafts/twin-basics/ch-staleness.md")
    body = ITS_FILES[route][0]
    assert confirmed(client, route, body).status_code == 200


def test_a_rolling_back_bound_session_refuses_the_write(project, client, monkeypatch):
    _bind(client, monkeypatch, working=False, rolling=True)
    before = tree_state(project)
    answer = _send(client, "/api/draft/references", {"draft": SURVEY})
    assert answer.status_code == 409, answer.text
    assert answer.json()["refusal"]["message"] == _authored.ROLLING
    assert tree_state(project) == before


def test_an_unfinished_carry_refuses_the_write_before_its_snapshot(project, client):
    folder = _steps.journal_dir()
    folder.mkdir(exist_ok=True)
    step = {"op": "write", "path": _steps._relative(project / SURVEY)}
    (folder / "tx.committed.json").write_text(json.dumps({"steps": [step]}), encoding="utf-8")
    before = tree_state(project)
    answer = _send(client, "/api/draft/references", {"draft": SURVEY})
    assert answer.status_code == 409, answer.text
    assert "still has files to place here" in answer.json()["refusal"]["message"]
    assert tree_state(project) == before


def test_a_turn_running_on_another_draft_does_not_refuse_the_write(project, client, monkeypatch):
    _bind(client, monkeypatch, working=True, draft=TRUST)
    assert _send(client, "/api/draft/references", {"draft": SURVEY}).status_code == 200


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
    assert WRITES_ITS_FILES <= named
    assert named.isdisjoint(LEAVES_THE_DRAFT_ALONE)
    assert named | LEAVES_THE_DRAFT_ALONE == set(routes)


def test_every_authored_route_is_one_the_census_has_read(client):
    assert set(client.app.app.state.authored) == set(_authored_routes())


def test_no_route_asks_whether_a_turn_runs_instead_of_whether_the_agent_works():
    folder = Path(routes_package.__path__[0])
    found = [p.name for p in folder.glob("*.py") if re.search(r"\.running\b", p.read_text("utf-8"))]
    assert found == []


def test_the_carry_dialog_shows_the_refusals_own_words():
    labels = (REPO_ROOT / "frontend" / "src" / "carry" / "labels.ts").read_text("utf-8")
    assert f'export const WRITING = "{_authored.WRITING}";' in labels
    assert f'export const ROLLING = "{_authored.ROLLING}";' in labels


def test_stamp_says_a_hand_edit_is_no_longer_noticed(client):
    asked = confirm(client, "/api/draft/dossier/stamp", {"draft": SURVEY}).json()
    assert asked["text"] == (
        f"This records `{SURVEY}`'s current text in its scope.md as the point the agent "
        "starts from. If you edited the draft by hand since the last stamp, the agent's "
        "next revision will not notice those edits."
    )
