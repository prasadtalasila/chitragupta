import os
from pathlib import Path

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core.fingerprint import fingerprint
from chitragupta.webapp._routes import dossier_file
from tests.journal_named import refused, unfinished
from tests.webapp._edited import RAWS, edited_after, edited_before
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, check_bound_save, SURVEY, SURVEY_DOSSIER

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


@pytest.mark.parametrize("raw", list(RAWS.values()), ids=list(RAWS))
def test_the_text_read_and_its_fingerprint_are_of_the_same_bytes(project, client, raw):
    name = Path(SURVEY_DOSSIER) / "scope.md"
    path = project / name
    path.write_bytes(raw)
    with edited_before(dossier_file, "fingerprint", path, b"# Theirs\n"):
        found = _read(client)
    assert found["text"] == raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    assert found["expect"] == fingerprint([name], {name: raw})
    assert _save(client, found["text"], found["expect"]).status_code == 409
    assert path.read_bytes() == b"# Theirs\n"
    path.write_bytes(raw)
    assert _read(client)["expect"] == found["expect"]
    assert _save(client, found["text"], found["expect"]).status_code == 200
    assert path.read_bytes() == found["text"].encode("utf-8")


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
    refusal = answer.json()["refusal"]
    assert (refusal["reason"], refusal["message"]) == ("changed", dossier_file.MOVED)
    assert tree_state(project) == before


def test_an_edit_during_the_snapshot_refuses_the_save(project, client):
    path = project / SURVEY_DOSSIER / "scope.md"
    found = _read(client)
    before = snapshots.list_versions(project / SURVEY)
    with edited_after(dossier_file, "take_webapp_snapshot", path, b"# Theirs\r\n"):
        answer = _save(client, "# Mine\n", found["expect"])
    assert answer.status_code == 409, answer.text
    refusal = answer.json()["refusal"]
    assert (refusal["reason"], refusal["message"]) == ("changed", dossier_file.MOVED)
    assert path.read_bytes() == b"# Theirs\r\n"
    (kept,) = snapshots.list_versions(project / SURVEY)[len(before) :]
    assert kept.label.startswith("webapp-edit-")


def test_an_edit_just_after_the_write_refuses_the_next_save(project, client):
    path = project / SURVEY_DOSSIER / "scope.md"
    found = _read(client)
    with edited_after(dossier_file, "write_atomically", path, b"# Theirs\n"):
        first = _save(client, "# One\n", found["expect"])
    assert first.status_code == 200, first.text
    assert _save(client, "# Two\n", first.json()["expect"]).status_code == 409
    assert path.read_bytes() == b"# Theirs\n"
    kept = _save(client, "# Two\n", _read(client)["expect"]).json()
    assert kept["snapshot"].startswith("webapp-edit-")


def test_an_absent_file_is_404_naming_the_action_and_a_save_creates_nothing(project, client):
    answer = _get(client, "outline.md")
    assert answer.status_code == 404
    assert "Write the outline (`draft dossier skeleton`)" in answer.json()["refusal"]["message"]
    assert _save(client, "# Outline\n", "0" * 64, "outline.md").status_code == 404
    assert not (project / SURVEY_DOSSIER / "outline.md").exists()


@pytest.mark.parametrize("name", ["evidence.md", "../survey/scope.md", "README.md"])
def test_only_the_humans_own_files_are_saved(project, client, name):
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


@pytest.mark.parametrize("running, status", [(True, 409), (False, 200)])
def test_a_running_bound_turn_refuses_the_save_and_one_between_turns_says_so(
    project, client, monkeypatch, running, status
):
    check_bound_save(
        client,
        monkeypatch,
        running,
        status,
        lambda: _save(client, "# Mine\n", _read(client)["expect"]),
    )


FILES = "/api/draft/dossier/files"
LISTED = [
    "scope.md",
    "sections.md",
    "evidence.md",
    "rejected.md",
    "retrieval.md",
    "steering.md",
    "revisions.md",
    "README.md",
]


def _files(client, draft=SURVEY, **extra):
    return client.get(FILES, params={"draft": draft, **extra}, headers=HEADERS)


def test_a_dossiers_files_are_listed_in_order_the_humans_own_editable(project, client):
    answer = _files(client)
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert (found["draft"], found["dossier"]) == (SURVEY, SURVEY_DOSSIER)
    assert [entry["name"] for entry in found["files"]] == LISTED
    editable = {entry["name"] for entry in found["files"] if entry["editable"]}
    assert editable == {"scope.md", "sections.md", "steering.md"}
    assert all(entry["modified"].endswith("Z") for entry in found["files"])


def test_an_outline_written_since_is_listed_in_its_place(project, client):
    (project / SURVEY_DOSSIER / "outline.md").write_text("# Outline\n", encoding="utf-8")
    names = [entry["name"] for entry in _files(client).json()["files"]]
    assert names[:4] == ["scope.md", "sections.md", "outline.md", "evidence.md"]


def test_a_file_the_list_does_not_name_is_left_out(project, client):
    (project / SURVEY_DOSSIER / "notes.md").write_text("x", encoding="utf-8")
    assert "notes.md" not in [entry["name"] for entry in _files(client).json()["files"]]


def test_a_pipeline_file_is_read_but_not_editable(project, client):
    found = _read(client, "evidence.md")
    assert found["text"] == (project / SURVEY_DOSSIER / "evidence.md").read_text("utf-8")
    assert found["editable"] is False
    assert _read(client, "scope.md")["editable"] is True
    assert _save(client, "x", found["expect"], "evidence.md").status_code == 422


@pytest.mark.parametrize("name", ["../scope.md", "notes.md"])
def test_a_name_outside_the_list_is_refused(project, client, name):
    assert _get(client, name).status_code == 422


def test_a_draft_with_no_dossier_lists_nothing_and_answers_404(project, client):
    (project / "content" / "drafts" / "loose.md").write_text("# Loose\n", encoding="utf-8")
    assert _files(client, "content/drafts/loose.md").status_code == 404


@pytest.mark.parametrize("draft", ["papers/a.md", "config.toml"])
def test_only_a_drafts_dossier_is_listed(project, client, draft):
    assert _files(client, draft).status_code == 422


def test_the_list_takes_no_other_parameter(project, client):
    assert _files(client, write="1").status_code == 422


def test_an_absent_pipeline_file_is_404_saying_the_pipeline_writes_it(project, client):
    (project / SURVEY_DOSSIER / "rejected.md").unlink()
    answer = _get(client, "rejected.md")
    assert answer.status_code == 404
    assert "The pipeline creates it" in answer.json()["refusal"]["message"]


def test_a_symlinked_file_is_left_out_of_the_list(project, client):
    target = project / SURVEY_DOSSIER / "rejected.md"
    target.unlink()
    os.symlink(project / SURVEY_DOSSIER / "scope.md", target)
    assert "rejected.md" not in [entry["name"] for entry in _files(client).json()["files"]]


def test_a_symlinked_dossier_is_not_listed(project, client):
    folder = project / SURVEY_DOSSIER
    os.rename(folder, folder.with_name("moved"))
    os.symlink(folder.with_name("moved"), folder)
    assert _files(client).status_code == 403


def test_a_journal_naming_the_file_is_409_before_its_snapshot(project, client):
    found = _read(client)
    unfinished(project / SURVEY_DOSSIER / "scope.md")
    before = tree_state(project)
    answer = _save(client, found["text"] + "\nMore.\n", found["expect"])
    assert answer.status_code == 409, answer.text
    assert answer.json()["refusal"]["message"] == refused("The save")
    assert tree_state(project) == before


def test_a_journal_naming_another_file_refuses_nothing(project, client):
    found = _read(client)
    unfinished(project / SURVEY_DOSSIER / "outline.md")
    assert _save(client, found["text"] + "\nMore.\n", found["expect"]).status_code == 200


def test_the_figure_conventions_are_read_and_never_saved(project, client):
    refused = _get(client, "figure-conventions.md")
    assert refused.status_code == 404
    path = project / SURVEY_DOSSIER / "figure-conventions.md"
    path.write_text("# Figure conventions\n", encoding="utf-8")
    found = _read(client, "figure-conventions.md")
    assert (found["text"], found["editable"]) == ("# Figure conventions\n", False)
    names = [entry["name"] for entry in _files(client).json()["files"]]
    assert names[-2:] == ["figure-conventions.md", "README.md"]
    assert _save(client, "x", found["expect"], "figure-conventions.md").status_code == 422


def test_each_section_sections_md_holds_gives_its_evidence_when_the_headings_differ(
    project, client
):
    draft = project / SURVEY
    text = draft.read_text(encoding="utf-8")
    draft.write_text(
        text.replace("## 2. Keeping the twin true", "## 2. Renamed since") + "\n## References\n",
        encoding="utf-8",
    )

    def read(path, **params):
        return client.get(
            f"/api/draft/dossier/{path}", params={"draft": SURVEY, **params}, headers=HEADERS
        )

    found = read("sections").json()
    recorded = [each["title"] for each in found["recorded"]]
    headings = [each["title"] for each in found["sections"]]
    assert "2. Keeping the twin true" in recorded and "References" not in recorded
    assert "References" in headings and read("brief", section="References").status_code == 404
    assert [read("brief", section=title).json()["section"] for title in recorded] == recorded
