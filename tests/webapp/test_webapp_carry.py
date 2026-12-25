import json

import pytest
from fastapi.testclient import TestClient

from chitragupta.core import _journal_steps, config
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.webapp import _executor
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import _authored
from chitragupta.webapp._routes.carry import UNDO
from tests.core.draft.carry.conftest import abandoned
from tests.core.draft.carry.conftest import elsewhere, extend, sample  # noqa: F401
from tests._ledger_items import add_item
from tests.document_schemas import mismatch
from tests.webapp._papers import INTEROP, TITLES
from tests.webapp.authored import HEADERS, SURVEY, TRUST, UNIT_DRAFT
from tests.webapp.conftest import PORT, TOKEN

TARGETS = "/api/draft/carry/targets"
PLAN = "/api/draft/carry/plan"
APPLY = "/api/draft/carry/apply"
UNDO_ROUTE = "/api/draft/carry/undo"
LIST = "/api/draft/carry/list"
CHAPTER = "content/drafts/dt-overview/staleness-chapter.md"
NOTES = "content/drafts/other-topic/notes.md"
TWO = "2. Keeping the twin true"
FOUR = "4. Integrating with everything else"


@pytest.fixture(autouse=True)
def _interop_parsed(project):
    add_item(INTEROP, parsed_text="page one\fpage two", title=TITLES[INTEROP])


class _Session:
    def __init__(self, working):
        self.working, self.rolling = working, False


def _tree():
    return {
        path: path.read_bytes()
        for path in sorted(config.CONTENT_DIR.rglob("*"))
        if path.is_file()
        and path.suffix != ".sqlite"
        and not {"versions", "authorship"} & set(path.parts)
        and ".journal" not in path.parts
        and path.name != "revisions.md"
    }


def _bind(client, monkeypatch, running, drafts):
    sessions = client.app.app.state.sessions
    monkeypatch.setattr(
        sessions, "bound_to", lambda draft: [_Session(running)] if draft in drafts else []
    )


def _body(target=CHAPTER, section=FOUR, **changed):
    return {"source": SURVEY, "target": target, "section": section, **changed}


def _planned(client, **changed):
    answer = client.post(PLAN, json=_body(**changed), headers=HEADERS)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _sent(found):
    return {"expect": found["expect"], "plan_digest": found["plan_digest"]}


def _apply(client, **changed):
    found = _planned(client, **changed)
    return client.post(APPLY, json={**_body(**changed), **_sent(found)}, headers=HEADERS)


def _undo(client, carry, draft=CHAPTER):
    return client.post(UNDO_ROUTE, json={"draft": draft, "carry": carry}, headers=HEADERS)


def _listed(client, draft=CHAPTER):
    answer = client.get(LIST, params={"draft": draft}, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    assert mismatch(answer.json(), "api/carry-list") is None
    return answer.json()["carries"]


def test_the_targets_are_the_other_markdown_drafts_with_a_dossier_and_the_rest_say_why(
    sample, client
):
    outline = sample.dossier(sample.chapter) / "outline.md"
    outline.write_text(
        "## 3.1 Motivation\n\nbrief: why\n\n## Coming next\n\nbrief: later\n\n"
        "## 3.2 Definitions\n\nbrief: terms\n\n## Last of all\n\nbrief: end\n",
        newline="\n",
    )
    answer = client.get(TARGETS, params={"draft": SURVEY}, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert mismatch(found, "api/carry-targets") is None
    assert (found["source"], found["eligible"], found["reason"]) == (SURVEY, True, None)
    chapter = next(t for t in found["targets"] if t["draft"] == CHAPTER)
    assert chapter["genre"] == "textbook-chapter"
    assert chapter["headings"][1:3] == ["Learning objectives", "3.1 Motivation"]
    assert chapter["unwritten"] == [
        {"heading": "Coming next", "before": "3.2 Definitions"},
        {"heading": "Last of all", "before": None},
    ]
    assert SURVEY not in {t["draft"] for t in found["targets"]}
    reasons = {entry["draft"]: entry["reason"] for entry in found["ineligible"]}
    assert "not a Markdown draft" in reasons[TRUST]
    assert "has no dossier" in reasons[UNIT_DRAFT]


def test_a_target_an_agent_is_writing_is_listed_as_ineligible_and_a_tex_source_says_why(
    sample, client, monkeypatch
):
    _bind(client, monkeypatch, True, {CHAPTER})
    found = client.get(TARGETS, params={"draft": SURVEY}, headers=HEADERS).json()
    assert CHAPTER not in {t["draft"] for t in found["targets"]}
    assert {"draft": CHAPTER, "reason": _authored.WRITING} in found["ineligible"]
    tex = client.get(TARGETS, params={"draft": TRUST}, headers=HEADERS).json()
    assert tex["eligible"] is False and "not a Markdown draft" in tex["reason"]


def test_the_targets_of_a_missing_draft_are_not_found_and_a_stray_parameter_is_refused(
    client, sample
):
    missing = client.get(TARGETS, params={"draft": "content/drafts/none.md"}, headers=HEADERS)
    assert missing.status_code == 404
    stray = client.get(TARGETS, params={"draft": SURVEY, "x": "1"}, headers=HEADERS)
    assert stray.status_code == 422
    assert client.get(LIST, params={"draft": SURVEY, "x": "1"}, headers=HEADERS).status_code == 422


def test_the_plan_is_the_dry_run_with_per_block_answers_and_writes_nothing(sample, client):
    extend(sample)
    before = _tree()
    found = _planned(client, section=TWO, refs={"table strategies": "leave"})
    assert found["applied"] is False and found["carry"] is None
    assert found["brought"] == []
    assert [(c["subject"], c["taken"]) for c in found["choices"]] == [("table strategies", "leave")]
    assert mismatch(found, "draft carry") is None
    assert _tree() == before


def test_the_plan_names_an_acronym_the_target_never_expands(sample, client):
    text = sample.survey.read_text(encoding="utf-8")
    text = text.replace("## 2. Keeping", "A Digital Twin (DT) mirrors one asset.\n\n## 2. Keeping")
    text = text.replace("Trust is behavioural", "Every DT keeps step.\n\nTrust is behavioural")
    sample.survey.write_text(text, encoding="utf-8", newline="\n")
    found = _planned(client, section=TWO)
    assert any(
        w.startswith("The carried text uses DT, which the target") for w in found["warnings"]
    )
    assert any(w.startswith("The carried text uses DT") for w in found["left_for_you"])


def test_apply_carries_and_answers_with_the_command_and_no_agent_bound(sample, client):
    answer = _apply(client)
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert mismatch(found, "api/carried") is None
    assert found["applied"] is True and found["agent_bound"] is False
    assert found["command"].startswith("python -m chitragupta.draft carry ")
    assert "--apply" in found["command"]
    assert (config.PROJECT_ROOT / found["record"]).is_file()


@pytest.mark.parametrize(
    "moved",
    [
        CHAPTER,
        "content/dossiers/dt-overview/staleness-chapter/rejected.md",
        "content/dossiers/dt-overview/survey/evidence.md",
    ],
)
def test_a_file_the_plan_read_changing_before_apply_is_409_and_nothing_is_written(
    sample, client, moved
):
    sent = _sent(_planned(client))
    path = config.PROJECT_ROOT / moved
    path.write_bytes(path.read_bytes() + b"\n")
    before = _tree()
    answer = client.post(APPLY, json={**_body(), **sent}, headers=HEADERS)
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"].startswith(f"{moved} changed since the carry")
    assert _tree() == before
    assert not (sample.dossier(sample.chapter) / "carries").exists()


def test_apply_with_ticks_answers_with_a_command_that_reproduces_them(sample, client):
    extend(sample)
    answer = _apply(client, section=TWO, refs={"table strategies": "leave"})
    assert answer.status_code == 200, answer.text
    assert "--ref 'table strategies=leave'" in answer.json()["command"]


def test_apply_with_no_fingerprints_is_409_and_writes_nothing(sample, client):
    found = _planned(client)
    before = _tree()
    body = {**_body(), "expect": {}, "plan_digest": found["plan_digest"]}
    answer = client.post(APPLY, json=body, headers=HEADERS)
    assert answer.status_code == 409
    assert "changed since the carry was shown" in answer.json()["refusal"]["message"]
    assert _tree() == before


def test_apply_with_ticks_other_than_the_plan_shown_is_409(sample, client):
    extend(sample)
    sent = _sent(_planned(client, section=TWO, refs={"table strategies": "leave"}))
    before = _tree()
    answer = client.post(APPLY, json={**_body(section=TWO), **sent}, headers=HEADERS)
    assert answer.status_code == 409
    assert "differs from the one shown" in answer.json()["refusal"]["message"]
    assert _tree() == before


@pytest.mark.parametrize(
    "move, bound",
    [(False, CHAPTER), (True, CHAPTER), (True, SURVEY)],
)
def test_an_agent_writing_a_draft_the_carry_writes_refuses_it(
    sample, client, monkeypatch, move, bound
):
    sent = _sent(_planned(client, move=move))
    _bind(client, monkeypatch, True, {bound})
    body = {**_body(move=move), **sent}
    answer = client.post(APPLY, json=body, headers=HEADERS)
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == _authored.WRITING


def test_a_copy_ignores_an_agent_writing_the_source(sample, client, monkeypatch):
    _bind(client, monkeypatch, True, {SURVEY})
    assert _apply(client).status_code == 200


def test_an_agent_bound_between_turns_lets_the_carry_through_and_says_so(
    sample, client, monkeypatch
):
    _bind(client, monkeypatch, False, {CHAPTER})
    answer = _apply(client)
    assert answer.status_code == 200
    assert answer.json()["agent_bound"] is True


def test_a_move_then_undo_restores_both_drafts_and_dossiers_and_removes_what_it_made(
    sample, elsewhere, client
):
    extend(sample)
    before = _tree()
    found = _apply(client, target=NOTES, section=TWO, move=True).json()
    created = [entry["path"] for entry in _record(found)["created"]]
    assert any(path.endswith("figures/sync-loop.tex") for path in created)
    [listed] = _listed(client, NOTES)
    assert (listed["id"], listed["undoable"], listed["kind"]) == (found["carry"], True, "move")
    answer = _undo(client, found["carry"], NOTES)
    assert answer.status_code == 200, answer.text
    undone = answer.json()
    assert mismatch(undone, "api/carry-undone") is None
    assert (undone["command"], undone["agent_bound"]) == (UNDO, False)
    assert (undone["overwritten"], undone["unplaced"]) == ([], [])
    assert undone["deleted"] == [*created, found["record"]]
    assert _tree() == before
    assert _listed(client, NOTES) == []


def _record(found):
    return json.loads((config.PROJECT_ROOT / found["record"]).read_text(encoding="utf-8"))


def test_undo_after_an_edit_to_a_file_the_carry_wrote_is_409_naming_it(sample, client):
    found = _apply(client).json()
    sample.chapter.write_text(
        sample.chapter.read_text(encoding="utf-8") + "\nLater.\n", newline="\n"
    )
    after = _tree()
    answer = _undo(client, found["carry"])
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"].startswith(f"{CHAPTER} changed after the carry")
    assert _tree() == after
    [listed] = _listed(client)
    assert (listed["undoable"], listed["changed"]) == (False, CHAPTER)


def test_a_malformed_record_is_listed_unreadable_and_its_undo_is_refused(sample, client):
    found = _apply(client).json()
    path = config.PROJECT_ROOT / found["record"]
    record = _record(found)
    del record["written"]
    path.write_text(json.dumps(record), encoding="utf-8", newline="\n")
    [listed] = _listed(client)
    assert (listed["id"], listed["readable"], listed["undoable"]) == (found["carry"], False, False)
    assert "its written is missing or malformed" in listed["reason"]
    assert _undo(client, found["carry"]).status_code == 422


def test_undo_after_an_edit_to_steering_md_keeps_it(sample, client):
    found = _apply(client).json()
    steering = sample.dossier(sample.chapter) / "steering.md"
    steering.write_text("Plain words.\n", encoding="utf-8", newline="\n")
    assert _undo(client, found["carry"]).status_code == 200
    assert steering.read_text(encoding="utf-8") == "Plain words.\n"


def test_undo_works_from_a_fresh_server(sample, client, app_dir, sessions):
    before = _tree()
    found = _apply(client).json()
    fresh = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    with TestClient(fresh, base_url=f"http://127.0.0.1:{PORT}") as again:
        [listed] = _listed(again)
        assert listed["undoable"] is True
        assert _undo(again, found["carry"]).status_code == 200
    assert _tree() == before


def test_undo_while_an_agent_writes_a_moved_source_is_409(sample, client, monkeypatch):
    found = _apply(client, move=True).json()
    _bind(client, monkeypatch, True, {SURVEY})
    answer = _undo(client, found["carry"])
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == _authored.WRITING


def test_undo_with_an_agent_bound_between_turns_says_so(sample, client, monkeypatch):
    found = _apply(client).json()
    _bind(client, monkeypatch, False, {CHAPTER})
    assert _undo(client, found["carry"]).json()["agent_bound"] is True


def test_undo_of_an_unknown_carry_is_404_and_a_bad_id_422(sample, client):
    assert _undo(client, "20261214-000000-abcd").status_code == 404
    assert _undo(client, "../x").status_code == 422


def test_a_tick_for_a_block_the_selection_does_not_cite_is_refused(sample, client):
    extend(sample)
    answer = client.post(
        PLAN, json=_body(section=TWO, refs={"table strategy": "leave"}), headers=HEADERS
    )
    assert answer.status_code == 400
    assert "table strategy, which the selection does not cite" in answer.text


def _started(app_dir, sessions):
    fresh = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    with TestClient(fresh, base_url=f"http://127.0.0.1:{PORT}") as again:
        return _listed(again)


def test_the_carry_list_reports_an_unfinished_journal_and_writes_nothing(
    sample, client, monkeypatch
):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    before = _tree()
    answer = client.get(LIST, params={"draft": CHAPTER}, headers=HEADERS).json()
    assert mismatch(answer, "api/carry-list") is None
    assert answer["unfinished"] == [carry]
    assert _tree() == before
    assert (config.CONTENT_DIR / ".journal" / f"{carry}.committed.json").is_file()


def test_webapp_start_finishes_an_abandoned_committed_journal(
    sample, client, app_dir, sessions, monkeypatch, caplog
):
    planned = plan_carry(sample.survey, sample.chapter, Request(section=FOUR)).writes
    carry = abandoned(sample, monkeypatch, sample.chapter)
    assert sample.chapter.read_bytes() != planned[sample.chapter]
    _started(app_dir, sessions)
    assert sample.chapter.read_bytes() == planned[sample.chapter]
    assert not (config.CONTENT_DIR / ".journal" / f"{carry}.committed.json").exists()
    assert caplog.text == ""
    assert client.get(LIST, params={"draft": CHAPTER}, headers=HEADERS).json()["unfinished"] == []


def test_webapp_start_names_a_file_placed_over_an_edit(
    sample, app_dir, sessions, monkeypatch, caplog
):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    sample.chapter.write_text("edited since\n", encoding="utf-8")
    _started(app_dir, sessions)
    assert (
        f"Carry, Undo or rollback {carry} was finished at start-up over an edit made since to "
        f"{CHAPTER}." in caplog.text
    )


def test_webapp_start_names_a_file_it_still_cannot_place(
    sample, app_dir, sessions, monkeypatch, caplog
):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    real = _journal_steps._place_one

    def refused(entry, guard, overwritten):
        if entry["path"] == CHAPTER:
            raise OSError("disk full")
        real(entry, guard, overwritten)

    monkeypatch.setattr(_journal_steps, "_place_one", refused)
    _started(app_dir, sessions)
    assert (
        f"Carry, Undo or rollback {carry} still has files to place: {CHAPTER} (disk full). The "
        "next "
        "carry, Undo or rollback on these drafts, or the next webapp start, places them."
    ) in caplog.text


def test_webapp_start_survives_a_journal_it_cannot_lock(
    sample, app_dir, sessions, monkeypatch, caplog
):
    carry = abandoned(sample, monkeypatch, sample.chapter)

    def refused(*_args, **_kwargs):
        raise PermissionError("read-only file system")

    monkeypatch.setattr(_executor, "recover", refused)
    assert [found["id"] for found in _started(app_dir, sessions)] == [carry]
    assert (
        "The redo journal could not be recovered at start-up: read-only file system" in caplog.text
    )


def test_webapp_start_survives_a_journal_naming_a_path_no_file_system_takes(
    sample, app_dir, sessions, monkeypatch, caplog
):
    def refused(*_args, **_kwargs):
        raise ValueError("embedded null character in path")

    monkeypatch.setattr(_executor, "recover", refused)
    _started(app_dir, sessions)
    assert (
        "The redo journal could not be recovered at start-up: embedded null character in path"
        in caplog.text
    )


def test_webapp_start_names_a_file_changed_after_it_was_placed_and_leaves_it(
    sample, app_dir, sessions, monkeypatch, caplog
):
    carry = abandoned(sample, monkeypatch, sample.chapter)
    record = sample.dossier(sample.chapter) / "carries" / f"{carry}.json"
    record.write_text("{}\n", encoding="utf-8")
    _started(app_dir, sessions)
    assert record.read_text(encoding="utf-8") == "{}\n"
    assert (
        f"Carry, Undo or rollback {carry} was finished at start-up, leaving alone "
        f"{draft_relpath(record)}: "
        "changed after it was placed."
    ) in caplog.text
    assert "still has files to place" not in caplog.text
    assert not (config.CONTENT_DIR / ".journal" / f"{carry}.committed.json").exists()
