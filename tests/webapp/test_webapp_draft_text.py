import pytest

from chitragupta.core.draft.dossier import _versions
from chitragupta.webapp._routes import draft_text
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY, TRUST, confirmed

TEXT = "/api/draft/text"
BROKEN = "\n\nA sentence that cites [@sample_not_in_the_ledger_2020].\n"


def _read(client, draft=SURVEY):
    answer = client.get(TEXT, params={"draft": draft}, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _save(client, text, expect, draft=SURVEY):
    return client.post(TEXT, json={"draft": draft, "text": text, "expect": expect}, headers=HEADERS)


def _labels(project, draft=SURVEY):
    return [snap.label for snap in _versions.list_versions(project / draft)]


def test_a_draft_is_read_with_the_fingerprint_a_save_must_carry(project, client):
    found = _read(client)
    assert found["text"] == (project / SURVEY).read_text("utf-8")
    assert len(found["expect"]) == 64


def test_a_draft_whose_file_is_gone_is_404(project, client):
    (project / SURVEY).unlink()
    answer = client.get(TEXT, params={"draft": SURVEY}, headers=HEADERS)
    assert answer.status_code == 404
    assert answer.json()["refusal"]["message"].startswith(f"No draft at {SURVEY}")


def test_a_save_is_written_as_sent_and_gated(project, client):
    found = _read(client)
    answer = _save(client, found["text"] + "\nMore.\n", found["expect"])
    assert answer.status_code == 200, answer.text
    saved = answer.json()
    assert (project / SURVEY).read_text("utf-8") == found["text"] + "\nMore.\n"
    assert [file["path"] for file in saved["gate"]["files"]] == [SURVEY]
    assert saved["expect"] == _read(client)["expect"]
    assert saved["agent_bound"] is False


def test_a_failing_gate_keeps_the_save_and_names_the_key(project, client):
    found = _read(client)
    saved = _save(client, found["text"] + BROKEN, found["expect"]).json()
    assert (project / SURVEY).read_text("utf-8").endswith(BROKEN)
    (gated,) = saved["gate"]["files"]
    assert gated["ok"] is False
    assert gated["unknown"][-1]["citekey"] == "sample_not_in_the_ledger_2020"


def test_a_stale_expect_is_409_and_writes_nothing_then_the_new_one_saves(project, client):
    found = _read(client)
    (project / SURVEY).write_text("# Changed in a terminal\n", encoding="utf-8")
    before = tree_state(project)
    answer = _save(client, "# Mine\n", found["expect"])
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == draft_text.MOVED
    assert tree_state(project) == before
    kept = _save(client, "# Mine\n", _read(client)["expect"])
    assert kept.status_code == 200
    assert (project / SURVEY).read_text("utf-8") == "# Mine\n"


def test_one_snapshot_for_a_run_of_saves_and_another_after_an_outside_write(project, client):
    before = len(_labels(project))
    first = _save(client, "# One\n", _read(client)["expect"]).json()
    second = _save(client, "# Two\n", first["expect"]).json()
    assert first["snapshot"].startswith("webapp-edit-") and second["snapshot"] is None
    assert len(_labels(project)) == before + 1
    (project / SURVEY).write_text("# Outside\n", encoding="utf-8")
    third = _save(client, "# Three\n", _read(client)["expect"]).json()
    assert third["snapshot"].startswith("webapp-edit-")
    assert len(_labels(project)) == before + 2


def test_a_draft_with_no_dossier_saves_with_no_snapshot(project, client):
    bare = "content/drafts/bare.md"
    (project / bare).write_text("# Bare\n", encoding="utf-8")
    saved = _save(client, "# Bare, edited\n", _read(client, bare)["expect"], bare).json()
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


def test_a_tex_draft_saves_too(project, client):
    found = _read(client, TRUST)
    assert _save(client, found["text"], found["expect"], TRUST).status_code == 200


@pytest.mark.parametrize("draft", ["papers/a.md", "content/drafts/a/figures/f.tex", "config.toml"])
def test_only_a_draft_is_read_or_saved(project, client, draft):
    assert client.get(TEXT, params={"draft": draft}, headers=HEADERS).status_code == 422
    assert _save(client, "x", "0" * 64, draft).status_code == 422


def test_the_references_rewrite_snapshots_first_and_gates_after(project, client):
    answer = confirmed(client, "/api/draft/references", {"draft": SURVEY})
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert found["snapshot"].startswith("webapp-37-")
    assert [file["path"] for file in found["gate"]["files"]] == [SURVEY]
    assert _labels(project)[-1] == found["snapshot"]


def test_apply_renames_snapshots_and_gates_and_prune_snapshots(project, client):
    renamed = confirmed(client, "/api/draft/dossier/apply-renames", {"draft": SURVEY}).json()
    assert renamed["snapshot"].startswith("webapp-15-") and renamed["gate"] is not None
    pruned = confirmed(client, "/api/draft/dossier/prune/apply", {"draft": SURVEY}).json()
    assert pruned["snapshot"].startswith("webapp-22-") and pruned["gate"] is None
    named = confirmed(
        client,
        "/api/draft/dossier/prune/apply",
        {"draft": SURVEY, "citekeys": ["sample_dt_sync_2023"]},
    )
    assert named.status_code == 200, named.text


class _Binder:
    def __init__(self, draft):
        self.draft = draft

    def state(self):
        return None if self.draft is None else {"draft": self.draft}


class _Bound:
    def __init__(self, draft):
        self.binder = _Binder(draft)


def test_the_sessions_bound_to_a_draft_are_those_whose_binding_names_it(sessions):
    held = [_Bound(SURVEY), _Bound(None), _Bound(TRUST)]
    sessions._all.extend(held)
    assert sessions.bound_to(SURVEY) == [held[0]]
    assert sessions.bound_to("content/drafts/none.md") == []
