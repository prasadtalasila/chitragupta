import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _stage
from chitragupta.core.draft.dossier._outline import span_digest
from chitragupta.core.draft.dossier._stage_command import build_dossier_stage
from chitragupta.webapp._routes import _authored, skeleton_keep
from tests.webapp._papers import SYNC
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY, confirm, confirmed

DRAFT = "content/drafts/fresh/chapter.md"
KEEP = "/api/draft/dossier/skeleton/keep"
SETTLE = "/api/draft/dossier/points/settle"
STAGE = "/api/draft/dossier/stage"
PLAN = "/api/draft/dossier/init/skeleton"
RENAME = "/api/draft/dossier/rename-heading/apply"
DROP = "/api/draft/dossier/drop-pick/apply"
INIT = "/api/draft/dossier/init/draft"
EMPTY = "/api/draft/dossier/init/outline"
CUT = f"**Point:** Staleness is a budget.\nIt is set [@{SYNC}].\n"
TEXT = f"# Fresh\n\n## Age\n\n**Point:** A value has an age.\nState moves [@{SYNC}].\n\n{CUT}"
SPAN = "State is pushed on every change."


@pytest.fixture
def skeleton(project):
    draft = project / DRAFT
    draft.parent.mkdir(parents=True)
    draft.write_text(TEXT, encoding="utf-8")
    dossier.init(draft, "textbook-chapter")
    folder = dossier.dossier_dir(draft)
    (folder / "evidence.md").write_text(f"## `{SYNC}`\n\nclaim: x\n", encoding="utf-8")
    build_dossier_stage(DRAFT, "skeleton")
    outline = f"# Fresh\n\n## Old age\n\npicks:\n- `{SYNC}`, p. 1: {SPAN}\n"
    (folder / "outline.md").write_text(outline, encoding="utf-8")
    return draft


def _labels(draft):
    return [snap.label for snap in snapshots.list_versions(draft)]


def _expect(client):
    found = client.get("/api/draft/text", params={"draft": DRAFT}, headers=HEADERS)
    return found.json()["expect"]


def _keep(client, **changed):
    body = {"draft": DRAFT, "expect": changed.get("expect") or _expect(client), **changed}
    return client.post(KEEP, json=body, headers=HEADERS)


def _points(client):
    answer = client.get("/api/draft/dossier/points", params={"draft": DRAFT}, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _refused(answer, status):
    assert answer.status_code == status, answer.text
    return answer.json()["refusal"]["message"]


def test_two_clicks_keep_one_snapshot(skeleton, client):
    skeleton.write_text(TEXT.replace(CUT, ""), encoding="utf-8")
    expect = _expect(client)
    first, second = _keep(client), _keep(client, expect=expect)
    assert first.status_code == second.status_code == 200, second.text
    assert first.json() == second.json() == {"draft": DRAFT, "snapshot": "002-skeleton-edited"}
    assert _labels(skeleton) == ["skeleton", "skeleton-edited"]
    assert _stage.stage_of_draft(skeleton) == "skeleton"


def test_a_draft_changed_since_the_page_read_it_is_not_kept(skeleton, client):
    expect = _expect(client)
    skeleton.write_text(TEXT.replace(CUT, ""), encoding="utf-8")
    before = tree_state(skeleton.parents[2])
    assert "changed after you confirmed it" in _refused(_keep(client, expect=expect), 409)
    assert tree_state(skeleton.parents[2]) == before


def test_what_is_no_skeleton_is_refused(project, client):
    text = client.get("/api/draft/text", params={"draft": SURVEY}, headers=HEADERS).json()
    assert "stage" not in text
    answer = _keep(client, draft=SURVEY, expect=text["expect"])
    assert "not a skeleton" in _refused(answer, 409)


def test_a_snapshot_that_fails_answers_its_reason(skeleton, client, monkeypatch):
    def full(*_args, **_kwargs):
        raise snapshots.VersionError("The disk is full.")

    monkeypatch.setattr(skeleton_keep, "save_edited", full)
    answer = _keep(client)
    assert answer.status_code >= 400
    assert answer.json()["refusal"]["message"] == "The disk is full."


def test_a_missing_draft_and_one_outside_the_drafts_are_refused(skeleton, client, project):
    answer = _keep(client, draft="content/drafts/fresh/none.md")
    assert "No such draft" in _refused(answer, 404)
    (project / "content/drafts/out").symlink_to(project)
    assert "outside the drafts" in _refused(_keep(client, draft="content/drafts/out/a.md"), 403)


def test_a_skeleton_is_not_kept_while_the_agent_writes_it(skeleton, client, monkeypatch):
    class Working:
        working, rolling = True, False

    monkeypatch.setattr(client.app.app.state.sessions, "bound_to", lambda _draft: [Working()])
    assert _refused(_keep(client), 409) == _authored.WRITING
    assert _labels(skeleton) == ["skeleton"]


def test_a_draft_text_says_the_stage_its_dossier_records(skeleton, client):
    found = client.get("/api/draft/text", params={"draft": DRAFT}, headers=HEADERS).json()
    assert found["stage"] == "skeleton"


def test_an_answer_settles_the_question(skeleton, client):
    skeleton.write_text(TEXT.replace("is a budget", "comes from the decision"), encoding="utf-8")
    (question,) = _points(client)["uncertain"]
    body = {"draft": DRAFT, "settle": [[question["id"], "same"]]}
    assert confirm(client, SETTLE, body).json()["title"] == "Record your answer?"
    answer = confirmed(client, SETTLE, body)
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["uncertain"] == _points(client)["uncertain"] == []


def test_a_points_read_takes_no_answer(skeleton, client):
    params = {"draft": DRAFT, "settle": "same"}
    answer = client.get("/api/draft/dossier/points", params=params, headers=HEADERS)
    assert answer.status_code == 422


@pytest.mark.parametrize(
    "stage, words", [("skeleton", "checks its citations"), ("expanding", "steering.md")]
)
def test_each_stage_says_what_it_does(skeleton, client, stage, words):
    assert words in confirm(client, STAGE, {"draft": DRAFT, "stage": stage}).json()["text"]


def test_a_draft_with_prose_is_refused_before_the_dialog_offers_it(project, client):
    (project / DRAFT).parent.mkdir(parents=True)
    (project / DRAFT).write_text("# Fresh\n", encoding="utf-8")
    body = {"draft": DRAFT, "genre": "survey"}
    assert confirmed(client, PLAN, body).json()["payload"]["stage"] == "skeleton-planned"
    asked = confirm(client, PLAN, {"draft": SURVEY, "genre": "survey"})
    assert "holds more than a title" in _refused(asked, 409)


def test_a_rename_shows_both_headings_and_changes_the_outline_alone(skeleton, client):
    (found,) = _points(client)["heading_mismatches"]
    assert (found["outline"], found["draft"], found["line"]) == ("Old age", "Age", 3)
    body = {"draft": DRAFT, "old": "Old age", "new": "Age"}
    said = confirm(client, RENAME, body).json()
    assert said["details"] == ["Now: Old age", "Then: Age"]
    assert "figures" not in said["text"]
    assert confirmed(client, RENAME, body).status_code == 200
    assert "## Age\n" in (dossier.dossier_dir(skeleton) / "outline.md").read_text("utf-8")
    assert skeleton.read_text("utf-8") == TEXT
    assert "outline" in _refused(confirm(client, RENAME, body), 404)


@pytest.mark.parametrize("count, words", [(1, "1 figures line of"), (2, "2 figures lines of")])
def test_a_rename_says_the_figures_lines_that_follow(skeleton, client, count, words):
    evidence = dossier.dossier_dir(skeleton) / "evidence.md"
    evidence.write_text("figures (Old age): a, b\n" * count, encoding="utf-8")
    body = {"draft": DRAFT, "old": "Old age", "new": "Age"}
    assert words in confirm(client, RENAME, body).json()["text"]


def test_a_drop_shows_the_outlines_line_and_removes_it(skeleton, client):
    body = {"draft": DRAFT, "heading": "Old age", "citekey": SYNC, "digest": span_digest(SPAN)}
    assert confirm(client, DROP, body).json()["details"] == [f"- `{SYNC}`, p. 1: {SPAN}"]
    assert confirmed(client, DROP, body).json()["payload"]["applied"] is True
    assert SPAN not in (dossier.dossier_dir(skeleton) / "outline.md").read_text("utf-8")
    assert "no pick" in _refused(confirm(client, DROP, body), 404)


def test_a_new_draft_can_be_asked_for_as_a_skeleton(project, client):
    body = {"draft": DRAFT, "genre": "survey", "title": "Fresh", "skeleton": True}
    assert "as a skeleton first" in confirm(client, INIT, body).json()["text"]
    assert confirmed(client, INIT, body).status_code == 200
    assert _stage.stage_of_draft(project / DRAFT) == "skeleton-planned"


def test_an_empty_outline_for_a_dossier_that_exists_says_only_that(skeleton, client):
    outline = dossier.dossier_dir(skeleton) / "outline.md"
    outline.unlink()
    body = {"draft": DRAFT, "genre": "textbook-chapter"}
    assert confirm(client, EMPTY, body).json()["title"] == "Start an empty outline?"
    assert confirmed(client, EMPTY, body).json()["payload"]["created"] == ["outline.md"]
    fresh = confirm(client, EMPTY, {"draft": "content/drafts/other.md", "genre": "survey"})
    assert "scope.md" in fresh.json()["text"]
