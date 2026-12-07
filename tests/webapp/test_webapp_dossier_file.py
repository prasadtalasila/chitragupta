import os

import pytest

from chitragupta.webapp._routes import dossier_file, draft_text
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY, SURVEY_DOSSIER

FILE = "/api/draft/dossier/file"


def _get(client, name, draft=SURVEY, **extra):
    return client.get(FILE, params={"draft": draft, "name": name, **extra}, headers=HEADERS)


def _read(client, name="scope.md"):
    answer = _get(client, name)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _save(client, text, expect, name="scope.md", draft=SURVEY):
    body = {"draft": draft, "name": name, "text": text, "expect": expect}
    return client.post(FILE, json=body, headers=HEADERS)


def test_a_dossier_file_is_read_with_the_fingerprint_a_save_must_carry(project, client):
    found = _read(client, "sections.md")
    assert found["text"] == (project / SURVEY_DOSSIER / "sections.md").read_text("utf-8")
    assert found["name"] == "sections.md" and found["draft"] == SURVEY
    assert len(found["expect"]) == 64


def test_a_save_is_written_as_sent_and_snapshotted_first(project, client):
    found = _read(client)
    first = _save(client, found["text"] + "\nMore.\n", found["expect"])
    assert first.status_code == 200, first.text
    assert (project / SURVEY_DOSSIER / "scope.md").read_text("utf-8").endswith("\nMore.\n")
    assert first.json()["snapshot"].startswith("webapp-edit-")
    assert first.json()["expect"] == _read(client)["expect"]
    second = _save(client, "# Scope\n", first.json()["expect"]).json()
    assert second["snapshot"] is None and second["agent_bound"] is False


def test_each_file_keeps_its_own_last_save(project, client):
    _save(client, "# Scope\n", _read(client)["expect"])
    saved = _save(client, "# Steering\n", _read(client, "steering.md")["expect"], "steering.md")
    assert saved.json()["snapshot"].startswith("webapp-edit-")


def test_a_file_changed_since_it_was_read_is_409_and_writes_nothing(project, client):
    found = _read(client)
    (project / SURVEY_DOSSIER / "scope.md").write_text("# Changed\n", encoding="utf-8")
    before = tree_state(project)
    answer = _save(client, "# Mine\n", found["expect"])
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == dossier_file.MOVED
    assert tree_state(project) == before


def test_an_absent_file_is_404_naming_the_action_and_a_save_creates_nothing(project, client):
    answer = _get(client, "outline.md")
    assert answer.status_code == 404
    assert "Write the outline (`draft dossier skeleton`)" in answer.json()["refusal"]["message"]
    assert _save(client, "# Outline\n", "0" * 64, "outline.md").status_code == 404
    assert not (project / SURVEY_DOSSIER / "outline.md").exists()


@pytest.mark.parametrize("name", ["evidence.md", "../survey/scope.md", "README.md"])
def test_only_the_humans_own_files_are_read_or_saved(project, client, name):
    assert _get(client, name).status_code == 422
    assert _save(client, "x", "0" * 64, name).status_code == 422


def test_a_parameter_the_route_does_not_take_is_refused(project, client):
    assert _get(client, "scope.md", write="1").status_code == 422


@pytest.mark.parametrize("draft", ["papers/a.md", "config.toml"])
def test_only_a_drafts_dossier_is_read_or_saved(project, client, draft):
    assert _get(client, "scope.md", draft).status_code == 422
    assert _save(client, "x", "0" * 64, draft=draft).status_code == 422


def test_a_symlinked_file_is_refused_even_inside_the_project(project, client):
    target = project / SURVEY_DOSSIER / "sections.md"
    target.unlink()
    os.symlink(project / SURVEY_DOSSIER / "scope.md", target)
    assert _get(client, "sections.md").status_code == 403
    assert _save(client, "x", "0" * 64, "sections.md").status_code == 403


def test_a_symlinked_dossier_is_refused_even_inside_the_dossiers(project, client):
    folder = project / SURVEY_DOSSIER
    os.rename(folder, folder.with_name("moved"))
    os.symlink(folder.with_name("moved"), folder)
    assert _get(client, "scope.md").status_code == 403


def test_a_symlinked_dossier_outside_the_dossiers_is_refused_by_the_core(project, client):
    folder = project / SURVEY_DOSSIER
    os.rename(folder, project / "elsewhere")
    os.symlink(project / "elsewhere", folder)
    answer = _get(client, "scope.md")
    assert answer.status_code == 422
    assert "outside" in answer.json()["refusal"]["message"]


def test_a_dossier_whose_draft_is_gone_saves_with_no_snapshot(project, client):
    (project / SURVEY).unlink()
    saved = _save(client, "# Scope\n", _read(client)["expect"]).json()
    assert saved["snapshot"] is None


class _Session:
    def __init__(self, running):
        self.running = running


@pytest.mark.parametrize("running, status", [(True, 409), (False, 200)])
def test_a_running_bound_turn_refuses_the_save_and_one_between_turns_says_so(
    project, client, monkeypatch, running, status
):
    sessions = client.app.app.state.sessions
    monkeypatch.setattr(
        sessions, "bound_to", lambda draft: [_Session(running)] if draft == SURVEY else []
    )
    answer = _save(client, "# Mine\n", _read(client)["expect"])
    assert answer.status_code == status
    if running:
        assert answer.json()["refusal"]["message"] == draft_text.WRITING
    else:
        assert answer.json()["agent_bound"] is True
