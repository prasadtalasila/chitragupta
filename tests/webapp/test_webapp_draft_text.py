import json
import time
from pathlib import Path

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core.draft.authorship import Run, _files, _store, drain, finish, start
from chitragupta.core.draft.style import fixed as style_fixed
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.style.occurrences import group_id, occurrence_id
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.refusals import Conflict
from chitragupta.webapp._queue import Cost
from chitragupta.webapp import _spare
from chitragupta.webapp._routes import draft_text
from tests.journal_named import refused, unfinished
from tests.webapp._edited import RAWS, edited_after, edited_before
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, check_bound_save, SURVEY, TRUST, confirmed
from tests.webapp.test_webapp_feedback import QUOTE, REWRITE, TAKEN

TEXT = "/api/draft/text"
BROKEN = "\n\nA sentence that cites [@sample_not_in_the_ledger_2020].\n"


def _read(client, draft=SURVEY):
    answer = client.get(TEXT, params={"draft": draft}, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _save(client, text, expect, draft=SURVEY, **more):
    body = {"draft": draft, "text": text, "expect": expect, **more}
    return client.post(TEXT, json=body, headers=HEADERS)


def _labels(project, draft=SURVEY):
    return [snap.label for snap in snapshots.list_versions(project / draft)]


def test_a_draft_is_read_with_the_fingerprint_a_save_must_carry(project, client):
    found = _read(client)
    assert found["text"] == (project / SURVEY).read_text("utf-8")
    assert len(found["expect"]) == 64


@pytest.mark.parametrize("raw", list(RAWS.values()), ids=list(RAWS))
def test_the_text_read_and_its_fingerprint_are_of_the_same_bytes(project, client, raw):
    (project / SURVEY).write_bytes(raw)
    with edited_before(draft_text, "fingerprint", project / SURVEY, b"# Theirs\n"):
        found = _read(client)
    assert found["text"] == raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    assert found["expect"] == fingerprint([Path(SURVEY)], {Path(SURVEY): raw})
    assert _save(client, found["text"], found["expect"]).status_code == 409
    assert (project / SURVEY).read_bytes() == b"# Theirs\n"
    (project / SURVEY).write_bytes(raw)
    assert _read(client)["expect"] == found["expect"]
    assert _save(client, found["text"], found["expect"]).status_code == 200
    assert (project / SURVEY).read_bytes() == found["text"].encode("utf-8")


def test_the_text_carries_the_title_the_steps_give_and_none_where_the_draft_has_none(
    project, client
):
    (entry,) = client.get(
        "/api/draft/dossier/status", params={"draft": SURVEY, "steps": True}, headers=HEADERS
    ).json()["dossiers"]
    assert _read(client)["title"] == entry["title"] != "survey"
    (project / SURVEY).write_text("No heading.\n", encoding="utf-8")
    assert "title" not in _read(client)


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


def test_a_save_of_a_crlf_draft_writes_lf_and_answers_the_fingerprint_of_what_it_wrote(
    project, client
):
    (project / SURVEY).write_bytes(b"# T\r\n\r\nOne.\r\n")
    found = _read(client)
    saved = _save(client, found["text"] + "More.\n", found["expect"])
    assert saved.status_code == 200, saved.text
    written = (project / SURVEY).read_bytes()
    assert written == b"# T\n\nOne.\nMore.\n"
    assert saved.json()["expect"] == fingerprint([Path(SURVEY)], {Path(SURVEY): written})
    assert saved.json()["expect"] == _read(client)["expect"]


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
    refusal = answer.json()["refusal"]
    assert (refusal["reason"], refusal["message"]) == ("changed", draft_text.MOVED)
    assert tree_state(project) == before
    kept = _save(client, "# Mine\n", _read(client)["expect"])
    assert kept.status_code == 200
    assert (project / SURVEY).read_text("utf-8") == "# Mine\n"


def _records(project):
    folder = dossier_dir(project / SURVEY)
    journal = _files.folder(project / SURVEY)
    held = [folder / "revisions.md", folder / "style-fixed.md"]
    held += [path for path in journal.rglob("*") if path.is_file()]
    return {path: path.read_bytes() for path in held if path.is_file()}


def test_an_edit_during_the_snapshot_refuses_the_save_and_nothing_records_it(project, client, lane):
    draft = project / SURVEY
    draft.write_bytes(f"# T\n\n{QUOTE}\n\nWe make a decision here.\n".encode("utf-8"))
    found, records, labels = _read(client), _records(project), _labels(project)
    theirs = found["text"].encode("utf-8") + b"\r\nTheirs.\r\n"
    text = found["text"].replace(QUOTE, REWRITE).replace("make a decision", "decide")
    taken = {**TAKEN, "action": "tighten", "label": "Tighten"}
    carried = {"accepted": [taken], "fixed": [DECISION]}

    with edited_after(draft_text, "take_webapp_snapshot", draft, theirs):
        answer = _save(client, text, found["expect"], **carried)

    assert answer.status_code == 409, answer.text
    refusal = answer.json()["refusal"]
    assert (refusal["reason"], refusal["message"]) == ("changed", draft_text.MOVED)
    assert draft.read_bytes() == theirs
    assert (_pending(project), lane, _records(project)) == ([], [], records)
    (label,) = [each for each in _labels(project) if each not in labels]
    assert label.startswith("webapp-edit-")
    assert _save(client, text, _read(client)["expect"], **carried).status_code == 200
    changed = {path.name for path, raw in _records(project).items() if records.get(path) != raw}
    assert {"revisions.md", "style-fixed.md"} <= changed


def test_an_edit_just_after_the_write_refuses_the_next_save(project, client):
    found = _read(client)
    with edited_after(draft_text, "write_atomically", project / SURVEY, b"# Theirs\n"):
        first = _save(client, "# One\n", found["expect"])
    assert first.status_code == 200, first.text
    assert _save(client, "# Two\n", first.json()["expect"]).status_code == 409
    assert (project / SURVEY).read_bytes() == b"# Theirs\n"
    kept = _save(client, "# Two\n", _read(client)["expect"]).json()
    assert kept["snapshot"].startswith("webapp-edit-")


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
    assert found["snapshot"].startswith("webapp-references-2")
    assert [file["path"] for file in found["gate"]["files"]] == [SURVEY]
    assert _labels(project)[-1] == found["snapshot"]


def test_apply_renames_snapshots_and_gates_and_prune_snapshots(project, client):
    renamed = confirmed(client, "/api/draft/dossier/apply-renames", {"draft": SURVEY}).json()
    assert renamed["snapshot"].startswith("webapp-apply-renames-2") and renamed["gate"] is not None
    pruned = confirmed(client, "/api/draft/dossier/prune/apply", {"draft": SURVEY}).json()
    assert pruned["snapshot"].startswith("webapp-prune-2") and pruned["gate"] is None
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


def test_a_read_says_a_session_holds_the_draft_and_nothing_where_none_does(project, client):
    sessions = client.app.app.state.sessions
    sessions._all.append(_Bound(SURVEY))
    assert _read(client)["agent_bound"] is True
    assert "agent_bound" not in _read(client, TRUST)
    sessions._all.clear()
    assert "agent_bound" not in _read(client)


def _pending(project):
    return sorted((_files.folder(project / SURVEY) / "pending").glob("*.json"))


@pytest.fixture
def lane(monkeypatch):
    asked = []
    monkeypatch.setattr(
        _spare, "begin", lambda request, mode, fn, **named: asked.append((fn, named))
    )
    return asked


def test_save_leaves_its_text_and_answers(project, client, lane):
    found = _read(client)

    answer = _save(client, "# One\n", found["expect"])

    assert answer.status_code == 200
    (waiting,) = _pending(project)
    assert json.loads(waiting.read_text(encoding="utf-8"))["after"] == "# One\n"
    assert _store.load(project / SURVEY).entries == []
    assert lane == [(drain, {"cost": Cost.QUICK, "draft": SURVEY})]


def test_nothing_is_diffed_before_a_save_answers(project, client, lane):
    (project / SURVEY).write_text("# Changed in a terminal\n", encoding="utf-8")

    _save(client, "# One\n", _read(client)["expect"])

    assert _store.load(project / SURVEY).entries == []
    (waiting,) = _pending(project)
    held = json.loads(waiting.read_text(encoding="utf-8"))
    assert held == {
        "before": "# Changed in a terminal\n",
        "after": "# One\n",
        "person": "person",
    }
    drain(SURVEY)
    assert len(_store.load(project / SURVEY).entries) == 2


def test_the_save_waits_before_the_draft_is_written(project, client, lane, monkeypatch):
    real, waiting = draft_text.write_atomically, []

    def write(path, data):
        waiting.append(len(_pending(project)))
        real(path, data)

    monkeypatch.setattr(draft_text, "write_atomically", write)

    _save(client, "# One\n", _read(client)["expect"])

    assert waiting == [1]


def test_save_is_recorded_after_the_response(project, client):
    _save(client, "# One\n", _read(client)["expect"])

    until = time.monotonic() + 30
    while _pending(project) and time.monotonic() < until:
        time.sleep(0.05)

    state = _store.load(project / SURVEY)
    assert state.labels.authors == ["person"]
    assert state.entries[-1]["by"] == {"person": "person"}


@pytest.mark.parametrize("refusal", [Conflict("full"), _spare.Dropped("again")])
def test_a_refused_lane_leaves_the_save_waiting(project, client, monkeypatch, refusal):
    def refuse(*_args, **_named):
        raise refusal

    monkeypatch.setattr(_spare, "begin", refuse)

    assert _save(client, "# One\n", _read(client)["expect"]).status_code == 200
    assert len(_pending(project)) == 1


def test_a_save_during_a_terminal_run_keeps_the_run(project, client, lane):
    draft = project / SURVEY
    start(draft, Run("codex", "s1"))
    _save(client, "mine\n", _read(client)["expect"])
    draft.write_text("mine agent\n", encoding="utf-8")
    finish(draft, Run("codex", "s1"))

    first, second = _store.load(draft).labels.authors
    assert first == "person" != second


LIGHT = "chitragupta.LightVerbs"
BREAKS = "\r\n\t\x00\x0b\x7f\x85\u2028\u2029"
DECISION = {
    "id": occurrence_id(group_id(LIGHT, "make a decision"), "we make a decision here.", 0),
    "rule": LIGHT,
    "match": "make a decision",
    "replacement": "decide",
}
VERY = {
    "id": occurrence_id(group_id("proselint.Very", "very"), "it is very good.", 0),
    "rule": "proselint.Very",
    "match": "very",
    "replacement": "",
}


def _save_fixing(project, client, text, fixed):
    (project / SURVEY).write_text("We make a decision here. It is very good.\n", encoding="utf-8")
    answer = _save(client, text, _read(client)["expect"], fixed=fixed)
    assert answer.status_code == 200, answer.text
    assert (project / SURVEY).read_text("utf-8") == text


def test_a_save_records_the_fixes_it_names(project, client):
    _save_fixing(project, client, "We decide here. It is good.\n", [DECISION, VERY])
    rows = style_fixed.read(project / SURVEY)
    assert {(row["match"], row["replacement"], row["by"]) for row in rows.values()} == {
        ("make a decision", "decide", "person"),
        ("very", "", "person"),
    }
    assert rows[DECISION["id"]]["sentence"] == "We make a decision here."


@pytest.mark.parametrize("name", ["CLAUDECODE", "CHITRAGUPTA_WRITE_SCOPE_FILE"])
def test_a_save_in_a_server_an_agent_started_records_the_persons_fix(
    project, client, monkeypatch, name
):
    monkeypatch.setenv(name, "1")
    _save_fixing(project, client, "We decide here.\n", [DECISION])
    [row] = style_fixed.read(project / SURVEY).values()
    assert row["by"] == "person"


def test_the_fixes_are_recorded_after_the_draft_is_written(project, client, monkeypatch):
    seen = []
    monkeypatch.setattr(
        draft_text, "record_saved", lambda path, *_: seen.append(path.read_text("utf-8"))
    )
    _save_fixing(project, client, "We decide here.\n", [DECISION])
    assert seen == ["We decide here.\n"]


def test_a_fix_undone_before_the_save_is_not_recorded(project, client):
    _save_fixing(project, client, "We make a decision here. It is good.\n", [DECISION, VERY])
    assert list(style_fixed.read(project / SURVEY)) == [VERY["id"]]


@pytest.mark.parametrize("more", [{}, {"fixed": []}])
def test_a_save_that_names_no_fix_records_none(project, client, caplog, more):
    (project / SURVEY).write_text("We make a decision here.\n", encoding="utf-8")
    answer = _save(client, "We decide here.\n", _read(client)["expect"], **more)
    assert answer.status_code == 200, answer.text
    assert not (dossier_dir(project / SURVEY) / "style-fixed.md").exists()
    assert "were not recorded" not in caplog.text


def test_a_fix_record_that_cannot_be_read_is_logged_and_the_save_answers(project, client, caplog):
    path = dossier_dir(project / SURVEY) / "style-fixed.md"
    path.write_bytes(b"caf\xe9\n")
    _save_fixing(project, client, "We decide here.\n", [DECISION])
    assert path.read_bytes() == b"caf\xe9\n"
    assert "the style fixes in survey.md were not recorded" in caplog.text


def test_a_failure_before_the_record_is_logged_too(project, client, monkeypatch, caplog):
    def refuse(*_args):
        raise PermissionError("no entry")

    monkeypatch.setattr(draft_text, "record_saved", refuse)
    _save_fixing(project, client, "We decide here.\n", [DECISION])
    assert "the style fixes in survey.md were not recorded: no entry" in caplog.text


@pytest.mark.parametrize("change", [{}, {"replacement": ""}, {"match": "x" * 200}])
def test_a_fix_within_bounds_is_taken(project, client, change):
    fixed = [{**DECISION, **change}] * 200
    assert _save(client, "# Mine\n", _read(client)["expect"], fixed=fixed).status_code == 200


@pytest.mark.parametrize(
    "fixed",
    [
        [DECISION] * 201,
        *([{**DECISION, name: ""}] for name in ("id", "rule", "match")),
        *([{**DECISION, name: "x" * 201}] for name in DECISION),
        *([{**DECISION, name: f"a{end}b"}] for name in DECISION for end in BREAKS),
        [{**DECISION, "match": "a\n"}],
        [{**DECISION, "more": 1}],
        [{name: value for name, value in DECISION.items() if name != "replacement"}],
    ],
)
def test_a_fix_of_another_shape_is_422_and_saves_nothing(project, client, fixed):
    before = tree_state(project)
    answer = _save(client, "# Mine\n", _read(client)["expect"], fixed=fixed)
    assert answer.status_code == 422
    assert tree_state(project) == before


def _named_unfinished(project, name):
    folder = dossier_dir(project / SURVEY)
    unfinished(project / SURVEY if name == "draft" else folder / name)


@pytest.mark.parametrize(
    ("name", "more"),
    [
        ("draft", {}),
        ("revisions.md", {"accepted": [TAKEN]}),
        ("style-fixed.md", {"fixed": [DECISION]}),
    ],
)
def test_a_journal_naming_a_file_the_save_writes_is_409_before_its_snapshot(
    project, client, name, more
):
    found = _read(client)
    _named_unfinished(project, name)
    before = tree_state(project)
    answer = _save(client, found["text"] + "\nMore.\n", found["expect"], **more)
    assert answer.status_code == 409, answer.text
    assert answer.json()["refusal"]["message"] == refused("The save")
    assert tree_state(project) == before


@pytest.mark.parametrize("name", ["revisions.md", "style-fixed.md"])
def test_a_journal_naming_a_record_this_save_does_not_write_refuses_nothing(project, client, name):
    found = _read(client)
    _named_unfinished(project, name)
    answer = _save(client, found["text"] + "\nMore.\n", found["expect"])
    assert answer.status_code == 200, answer.text
