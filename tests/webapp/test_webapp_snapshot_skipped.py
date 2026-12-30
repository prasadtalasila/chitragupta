import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core.draft import authorship
from chitragupta.core.draft.dossier import _runs, _versions, dossier_dir, session
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from chitragupta.webapp._routes import _authored
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY, confirm, confirmed

SNAPSHOT = "/api/draft/dossier/snapshot"
LABEL = {"draft": SURVEY, "label": "before edits"}
PASS = {**LABEL, "new_revision": True}
SINCE = "No text, TikZ figure or dossier note has changed since 001, sent to supervisor"


@pytest.fixture
def held(project):
    build_dossier_snapshot(str(project / SURVEY), "sent to supervisor")
    return project


def _said(client, body):
    answer = confirm(client, SNAPSHOT, body)
    assert answer.status_code == 200, answer.text
    return {key: answer.json()[key] for key in ("title", "text", "action", "blocked")}


def _versions_of(project):
    return [snap.label for snap in snapshots.list_versions(project / SURVEY)]


@pytest.mark.parametrize("body", [LABEL, {"draft": SURVEY}], ids=["labelled", "as it opens"])
def test_the_confirmation_says_there_is_nothing_to_do_and_names_the_version(held, client, body):
    before = tree_state(held)
    assert _said(client, body) == {
        "title": "Take a snapshot?",
        "text": f"{SINCE}, so there is no new version to take.",
        "action": None,
        "blocked": True,
    }
    assert tree_state(held) == before


def test_the_confirmation_says_that_only_a_pass_is_started(held, client):
    assert _said(client, PASS) == {
        "title": "Start a revision pass?",
        "text": f"{SINCE}, so this takes no new version and only starts a new revision pass in "
        "the retrieval log, labelled `before edits`.",
        "action": "Start a revision pass",
        "blocked": False,
    }


def test_a_pass_with_no_label_yet_asks_for_one(held, client):
    assert _said(client, {"draft": SURVEY, "new_revision": True}) == {
        "title": "Start a revision pass?",
        "text": f"{SINCE}, so this only starts a new revision pass: give it a label first.",
        "action": "Start a revision pass",
        "blocked": True,
    }


def test_a_snapshot_with_no_label_yet_asks_for_one(project, client):
    said = {"title": "Take a snapshot?", "text": "Give the label first.", "action": None}
    assert _said(client, {"draft": SURVEY}) == {**said, "blocked": True}
    assert _said(client, LABEL)["blocked"] is False


def test_a_snapshot_sent_with_no_label_is_refused(project, client):
    answer = confirmed(client, SNAPSHOT, {"draft": SURVEY})
    assert answer.status_code >= 400
    assert "needs a label" in answer.json()["refusal"]["message"]
    assert _versions_of(project) == []


def test_a_repeated_label_is_refused_though_nothing_changed(held, client):
    answer = confirm(client, SNAPSHOT, {"draft": SURVEY, "label": "Sent to supervisor"})
    assert answer.status_code >= 400
    assert "already has the label" in answer.json()["refusal"]["message"]


def test_a_confirmed_pass_takes_no_version_and_the_answer_says_so(held, client):
    answer = confirmed(client, SNAPSHOT, PASS)
    assert answer.status_code == 200, answer.text
    payload = answer.json()["payload"]
    assert payload["taken"] is False and payload["snapshot"] == "001-sent-to-supervisor"
    assert payload["said"] == (
        f"{SINCE}. No new version was taken. A new revision pass was started: before edits."
    )
    assert _versions_of(held) == ["sent to supervisor"]
    log = (dossier_dir(held / SURVEY) / "retrieval.md").read_text(encoding="utf-8")
    assert "| revision | before edits |" in log


def test_after_a_skill_finished_the_snapshot_is_taken_and_a_diff_can_name_it(project, client):
    _runs.finish_skill(project / SURVEY, "survey-writer", ("codex", "s1"))
    assert len(_versions_of(project)) == 1
    body = {"draft": SURVEY, "label": "sent to Ana"}
    assert _said(client, body)["blocked"] is False
    assert confirmed(client, SNAPSHOT, body).json()["payload"]["taken"] is True
    asked = {"draft": SURVEY, "against": "sent to Ana"}
    diff = client.post("/api/draft/diff", json=asked, headers=HEADERS)
    assert diff.status_code == 200, diff.text
    assert diff.json()["old"]["label"] == "sent to Ana"


def test_an_open_run_is_ended_by_a_snapshot_the_dialog_never_blocks(held, client, monkeypatch):
    monkeypatch.setattr(session, "run_session", lambda: None)
    _runs.mark_run(held / SURVEY, "start", None, ("codex", "s1"))
    assert _said(client, LABEL)["blocked"] is False
    assert confirmed(client, SNAPSHOT, LABEL).json()["payload"]["taken"] is True
    assert not authorship.run_open(held / SURVEY)


def _run(project):
    _runs.mark_run(project / SURVEY, "start", None, ("codex", "s1"))


def _figure(project):
    (project / SURVEY).parent.joinpath("figures", "sync-loop.txt").write_text("new\n", "utf-8")


def _version(project):
    _versions.take(project / SURVEY, trigger="manual", label="another", with_dossier=True)


@pytest.mark.parametrize("change", [_figure, _version, _run])
def test_a_change_to_what_was_compared_refuses_the_write(held, client, change):
    draft = held / SURVEY
    (draft.parent / "figures").mkdir(exist_ok=True)
    with draft.open("a", encoding="utf-8") as handle:
        handle.write("\n<!-- figure: figures/sync-loop -->\n")
    build_dossier_snapshot(str(draft), "with the figure")
    expect = confirm(client, SNAPSHOT, PASS).json()["expect"]
    change(held)
    before = tree_state(held)

    answer = client.post(SNAPSHOT, json={**PASS, "expect": expect}, headers=HEADERS)

    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == _authored.CHANGED
    assert tree_state(held) == before


def test_a_draft_that_is_not_utf_8_is_refused_in_the_dialog(held, client):
    (held / SURVEY).write_bytes(b"\xff")
    answer = confirm(client, SNAPSHOT, LABEL)
    assert answer.status_code >= 400
    assert "is not UTF-8" in answer.json()["refusal"]["message"]


def test_a_draft_that_is_gone_is_refused_as_before(held, client):
    (held / SURVEY).unlink()
    assert "No such draft" in confirmed(client, SNAPSHOT, LABEL).json()["refusal"]["message"]


def test_any_other_confirmation_is_never_blocked(project, client):
    said = confirm(client, "/api/draft/dossier/stamp", {"draft": SURVEY}).json()
    assert (said["action"], said["blocked"]) == (None, False)
