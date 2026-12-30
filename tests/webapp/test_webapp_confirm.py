import dataclasses

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.webapp._routes import _authored, draft_authored
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY, confirm, confirmed

SNAPSHOT = "/api/draft/dossier/snapshot"
STAMP = "/api/draft/dossier/stamp"
MARK = "/api/draft/dossier/mark-revision"
ROUTES = draft_authored.ROUTES
STAMPING = next(route for route in ROUTES if route.path == STAMP)


def _scope_md(project):
    return dossier_dir(project / SURVEY) / "scope.md"


@pytest.mark.parametrize("route", ROUTES, ids=lambda route: route.path)
def test_a_tier_4_route_without_expect_is_422_and_runs_nothing(project, client, route):
    before = tree_state(project)
    answer = client.post(route.path, json={"draft": SURVEY, "label": "x"}, headers=HEADERS)
    assert answer.status_code == 422
    assert any(entry["loc"][-1] == "expect" for entry in answer.json()["detail"])
    assert tree_state(project) == before


def test_the_confirmation_says_what_it_writes_and_writes_nothing(project, client):
    before = tree_state(project)
    answer = confirm(client, SNAPSHOT, {"draft": SURVEY, "label": "before edits"})
    assert answer.status_code == 200
    found = answer.json()
    assert found["title"] == "Take a snapshot?"
    assert f"`{SURVEY}`" in found["text"] and "`before edits`" in found["text"]
    assert len(found["expect"]) == 64
    assert found["snapshot"] is False
    assert found["choices"] is None
    assert tree_state(project) == before


def test_a_confirmed_snapshot_is_taken_and_answered_in_a_wrapper(project, client):
    answer = confirmed(client, SNAPSHOT, {"draft": SURVEY, "label": "before edits"})
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert found["payload"]["label"] == "before edits"
    assert found["snapshot"] is None and found["gate"] is None
    assert [snap.label for snap in snapshots.list_versions(project / SURVEY)][-1] == "before edits"


@pytest.mark.parametrize(
    ("label", "said"),
    [("2026", "is all digits"), ("!!", "letters or digits"), ("Before Edits", "already has")],
)
def test_a_label_the_snapshot_would_refuse_is_refused_before_it_is_confirmed(
    project, client, label, said
):
    assert (
        confirmed(client, SNAPSHOT, {"draft": SURVEY, "label": "before edits"}).status_code == 200
    )
    before = tree_state(project)
    answer = confirm(client, SNAPSHOT, {"draft": SURVEY, "label": label})
    assert answer.status_code >= 400
    assert said in answer.json()["refusal"]["message"]
    assert tree_state(project) == before


PASS = "It also starts a new revision pass in the retrieval log."


def test_the_confirmation_names_the_revision_pass(project, client):
    body = {"draft": SURVEY, "label": "sent"}
    plain = confirm(client, SNAPSHOT, body).json()
    ticked = confirm(client, SNAPSHOT, {**body, "new_revision": True}).json()
    assert ticked["text"] == f"{plain['text']} {PASS}"
    assert ticked["title"] == plain["title"] and ticked["expect"] != plain["expect"]


def test_a_confirmed_snapshot_starts_the_revision_pass_it_named(project, client):
    log = dossier_dir(project / SURVEY) / "retrieval.md"
    before = log.read_text(encoding="utf-8")
    body = {"draft": SURVEY, "label": "sent", "new_revision": True}
    answer = confirmed(client, SNAPSHOT, body)
    assert answer.status_code == 200, answer.text
    added = log.read_text(encoding="utf-8").removeprefix(before).splitlines()
    assert len(added) == 1 and "| revision | sent |" in added[0]


@pytest.mark.parametrize("there", [True, False], ids=["changed", "created"])
def test_a_retrieval_log_that_moved_since_the_confirmation_refuses_the_snapshot(
    project, client, there
):
    log = dossier_dir(project / SURVEY) / "retrieval.md"
    if not there:
        log.unlink()
    body = {"draft": SURVEY, "label": "sent", "new_revision": True}
    expect = confirm(client, SNAPSHOT, body).json()["expect"]
    with log.open("a", encoding="utf-8") as handle:
        handle.write("| a row |\n")
    before = tree_state(project)
    answer = client.post(SNAPSHOT, json={**body, "expect": expect}, headers=HEADERS)
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == _authored.CHANGED
    assert tree_state(project) == before


def test_a_revision_pass_that_cannot_be_logged_keeps_the_version_and_names_the_log(project, client):
    log = dossier_dir(project / SURVEY) / "retrieval.md"
    log.unlink()
    log.mkdir()
    body = {"draft": SURVEY, "label": "sent", "new_revision": True}
    answer = confirmed(client, SNAPSHOT, body)
    assert answer.status_code >= 400
    assert "retrieval.md" in answer.json()["refusal"]["message"]
    assert snapshots.latest(project / SURVEY).label == "sent"


def test_a_stale_expect_is_409_and_writes_nothing(project, client):
    expect = confirm(client, STAMP, {"draft": SURVEY}).json()["expect"]
    scope = _scope_md(project)
    scope.write_text(scope.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    before = tree_state(project)
    answer = client.post(STAMP, json={"draft": SURVEY, "expect": expect}, headers=HEADERS)
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == _authored.CHANGED
    assert tree_state(project) == before


def test_a_change_to_the_draft_itself_moves_the_expect(project, client):
    first = confirm(client, MARK, {"draft": SURVEY}).json()["expect"]
    (project / SURVEY).write_text("# Changed\n", encoding="utf-8")
    assert confirm(client, MARK, {"draft": SURVEY}).json()["expect"] != first


def test_mark_revision_with_no_label_marks_one(project, client):
    answer = confirmed(client, MARK, {"draft": SURVEY})
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["label"] == ""


def test_stamp_records_the_drafts_digest(project, client):
    answer = confirmed(client, STAMP, {"draft": SURVEY})
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["digest"]


def test_an_unknown_route_is_refused_by_the_confirmation(project, client):
    answer = confirm(client, "/api/draft/render", {"input_path": SURVEY})
    assert answer.status_code == 422
    assert answer.json()["detail"] == "`/api/draft/render` is not a write that asks first."


def test_a_confirmation_validates_the_routes_own_body(project, client):
    answer = confirm(client, SNAPSHOT, {"draft": SURVEY, "label": "x", "force": True})
    assert answer.status_code == 422
    assert answer.json()["detail"][0]["loc"] == ["body", "body", "force"]


@pytest.mark.parametrize(
    "draft",
    ["content/drafts/../config.toml", "papers/a.md", "content/drafts/a/figures/f.tex"],
)
def test_a_body_that_names_no_draft_is_422(project, client, draft):
    answer = confirm(client, STAMP, {"draft": draft})
    assert answer.status_code == 422


def test_a_draft_outside_the_drafts_folder_by_a_link_is_403(project, client):
    (project / "content" / "drafts" / "out").symlink_to(project)
    answer = confirm(client, STAMP, {"draft": "content/drafts/out/config.md"})
    assert answer.status_code == 403


def test_the_fingerprint_tells_an_absent_file_from_an_empty_one(tmp_path):
    path = tmp_path / "a.md"
    absent = _authored.fingerprint([path])
    path.write_bytes(b"")
    assert _authored.fingerprint([path]) != absent
    assert _authored.fingerprint([tmp_path]) == _authored.fingerprint([tmp_path])


def test_the_expect_is_bound_to_the_route_and_its_arguments_in_any_key_order(project):
    other = dataclasses.replace(STAMPING, path="/api/other")
    one = _authored.watched(STAMPING, {"draft": SURVEY, "label": "x"})
    assert one == _authored.watched(STAMPING, {"label": "x", "draft": SURVEY})
    assert one != _authored.watched(STAMPING, {"draft": SURVEY, "label": "y"})
    assert one != _authored.watched(other, {"draft": SURVEY, "label": "x"})


def test_a_route_that_gates_returns_the_gate_of_what_it_changed(project):
    route = dataclasses.replace(STAMPING, gate=lambda arguments: (arguments["draft"],))
    expect = _authored.watched(route, {"draft": SURVEY})
    found = _authored.perform(route, {"draft": SURVEY}, expect)
    assert [file["path"] for file in found["gate"]["files"]] == [SURVEY]


def test_a_route_that_snapshots_takes_one_with_the_dossier_first_and_says_so(project, client):
    route = dataclasses.replace(STAMPING, snapshot=lambda arguments: (arguments["draft"],))
    said = _authored.confirming(route, {"draft": SURVEY})
    assert said["snapshot"] is True
    assert said["details"] == [f"A snapshot of `{SURVEY}` and its dossier is taken first."]
    found = _authored.perform(route, {"draft": SURVEY}, said["expect"])
    assert found["snapshot"].startswith("webapp-stamp-2")
    assert snapshots.list_versions(project / SURVEY)[-1].label == found["snapshot"]


def test_a_draft_with_no_dossier_gets_no_snapshot_and_its_dialog_says_so(project):
    bare = "content/drafts/bare.md"
    (project / bare).write_text("# Bare\n", encoding="utf-8")
    route = dataclasses.replace(STAMPING, snapshot=lambda arguments: (bare,))
    said = _authored.confirming(route, {"draft": SURVEY})
    assert said["snapshot"] is False
    assert said["details"] == [f"`{bare}` has no dossier, so no snapshot is taken first."]
