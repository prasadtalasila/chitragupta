import shutil
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import _dismissed, actions as style_actions
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.style.notes import build_style_notes_show
from chitragupta.webapp._routes import style_authored
from tests.webapp._papers import FACTORY, OVERVIEW, SYNC
from tests.webapp.authored import HEADERS, SURVEY, confirm, confirmed
from tests.webapp.conftest import AUTH

PAPERS = f"{OVERVIEW},{SYNC}"
vale_only = pytest.mark.skipif(shutil.which("vale") is None, reason="vale not installed")
NEW = "content/drafts/dt-overview/styled.md"


def _styled(client):
    answer = confirmed(
        client, "/api/draft/dossier/style/from", {"draft": SURVEY, "from_spec": PAPERS}
    )
    assert answer.status_code == 200, answer.text
    return answer.json()


@vale_only
def test_measuring_the_style_writes_style_md_and_records_its_source(project, client):
    found = _styled(client)
    assert found["payload"]["verb"] == "draft dossier style"
    assert (dossier_dir(project / SURVEY) / "style.md").is_file()
    assert found["snapshot"] is not None


def test_the_style_confirmation_names_the_papers(project, client):
    said = confirm(client, "/api/draft/dossier/style/from", {"draft": SURVEY, "from_spec": PAPERS})
    assert said.status_code == 200, said.text
    assert PAPERS in said.json()["text"]


def test_the_style_confirmation_names_every_choice_of_a_mix(project, client):
    body = {"draft": SURVEY, "from_spec": ['collection "Digital twins"', OVERVIEW, SYNC]}
    said = confirm(client, "/api/draft/dossier/style/from", body)
    assert said.status_code == 200, said.text
    mix = f'collection "Digital twins", {OVERVIEW} and {SYNC}'
    assert f"the writing style of {mix} into" in said.json()["text"]
    body = {"draft": NEW, "genre": "survey", "style_from": [OVERVIEW, SYNC]}
    said = confirm(client, "/api/draft/dossier/init/style", body)
    assert f"the writing style of {OVERVIEW} and {SYNC} into" in said.json()["text"]


def test_an_empty_mix_is_refused(project, client):
    said = confirm(client, "/api/draft/dossier/style/from", {"draft": SURVEY, "from_spec": []})
    assert said.status_code == 422


@vale_only
def test_a_mix_is_measured_and_read_back_as_chosen(project, client):
    body = {"draft": SURVEY, "from_spec": [f"{OVERVIEW},{SYNC}", FACTORY, SYNC]}
    answer = confirmed(client, "/api/draft/dossier/style/from", body)
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["papers"] == sorted([OVERVIEW, SYNC, FACTORY])
    read = client.get("/api/draft/dossier/style", params={"draft": SURVEY}, headers=AUTH).json()
    assert read["chosen"] == {"collections": [], "papers": sorted([OVERVIEW, SYNC, FACTORY])}
    assert (read["observed"], read["conflicts"][0]["found_by"]) == ([], "table")


@vale_only
def test_the_style_check_reads_style_md(project, client):
    _styled(client)
    answer = client.get("/api/draft/dossier/style", params={"draft": SURVEY}, headers=AUTH)
    assert answer.status_code == 200, answer.text
    assert answer.json()["verb"] == "draft dossier style"


@vale_only
def test_the_style_read_answers_with_the_conflict_lines_it_cannot_read(project, client):
    _styled(client)
    with (dossier_dir(project / SURVEY) / "style.md").open("a", encoding="utf-8") as handle:
        handle.write("stray\n")
    answer = client.get("/api/draft/dossier/style", params={"draft": SURVEY}, headers=AUTH)
    assert answer.status_code == 200, answer.text
    (line,) = answer.json()["unreadable"]
    assert line.endswith("expected a conflict field, got 'stray'.")
    assert answer.json()["rows"]


def test_a_style_not_learnt_yet_is_told_apart_from_a_damaged_one(project, client):
    def refusal():
        answer = client.get("/api/draft/dossier/style", params={"draft": SURVEY}, headers=AUTH)
        return answer.status_code, answer.json()["refusal"]["reason"]

    assert refusal() == (404, "not_found")
    (dossier_dir(project / SURVEY) / "style.md").write_text("# Style\n", encoding="utf-8")
    assert refusal() == (422, "refused")


def test_the_style_confirmation_says_what_is_replaced_and_what_is_kept(project, client):
    said = confirm(client, "/api/draft/dossier/style/from", {"draft": SURVEY, "from_spec": PAPERS})
    text = said.json()["text"]
    assert "replacing what it held" not in text
    assert "The measured numbers are replaced" in text
    assert "ranges you edited, the observed patterns and the conflicts a skill found are kept" in (
        text
    )


def _hashed(citekey):
    con = ledger.connect()
    try:
        con.execute("UPDATE items SET pdf_hash = 'h1' WHERE citekey = ?", (citekey,))
        con.commit()
    finally:
        con.close()


def test_a_style_note_is_written_and_then_shown_fresh(project, client):
    _hashed(FACTORY)
    body = {"citekey": FACTORY, "note": "Short declarative sentences; few hedges."}
    answer = confirmed(client, "/api/draft/style-notes/write", body)
    assert answer.status_code == 200, answer.text
    shown = client.get("/api/draft/style-notes/show", params={"citekey": FACTORY}, headers=AUTH)
    assert shown.status_code == 200, shown.text
    assert shown.json()["state"] == "fresh"
    assert shown.json()["note"] == body["note"]
    assert shown.json() == build_style_notes_show(FACTORY)


@pytest.mark.parametrize("folder", ["style-notes", "style/citekeys"])
def test_a_note_changed_in_either_place_after_the_confirmation_is_409(project, client, folder):
    _hashed(FACTORY)
    note = project / "content" / folder / f"{FACTORY}.md"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("before", encoding="utf-8")
    body = {"citekey": FACTORY, "note": "Short declarative sentences; few hedges."}
    said = confirm(client, "/api/draft/style-notes/write", body)
    note.write_text("changed since", encoding="utf-8")
    expect = said.json()["expect"]
    late = client.post(
        "/api/draft/style-notes/write", json={**body, "expect": expect}, headers=HEADERS
    )
    assert late.status_code == 409, late.text
    assert note.read_text(encoding="utf-8") == "changed since"


def test_a_style_note_never_written_is_missing(project, client):
    shown = client.get("/api/draft/style-notes/show", params={"citekey": SYNC}, headers=AUTH)
    assert shown.json()["state"] == "missing"


@vale_only
def test_a_dossier_created_with_a_learnt_style_holds_style_md(project, client):
    (project / NEW).write_text("# Styled\n\n## One\n\ntext\n", encoding="utf-8")
    body = {"draft": NEW, "genre": "survey", "style_from": PAPERS}
    answer = confirmed(client, "/api/draft/dossier/init/style", body)
    assert answer.status_code == 200, answer.text
    assert (dossier_dir(project / NEW) / "style.md").is_file()


def test_a_stale_expect_is_409(project, client):
    body = {"draft": SURVEY, "from_spec": PAPERS}
    stale = {**body, "expect": "0" * 64}
    answer = client.post("/api/draft/dossier/style/from", json=stale, headers=HEADERS)
    assert answer.status_code == 409


STYLED = "content/drafts/dt-overview/styled-findings.md"
DEFECT = "# Styled\n\n## One\n\nThis is obviously true.\n"


def _findings(client):
    answer = client.get("/api/draft/style", params={"drafts": STYLED}, headers=AUTH)
    assert answer.status_code == 200, answer.text
    return answer.json()["drafts"][0]["findings"]


def _styled_draft(project, client):
    (project / STYLED).write_text(DEFECT, encoding="utf-8")
    dossier.init(project / STYLED, "survey")
    (found,) = _findings(client)
    return {"draft": STYLED, "id": found["occurrences"][0]["id"]}


@vale_only
def test_a_dismissal_shows_in_the_style_view_and_a_restore_undoes_it(project, client):
    body = _styled_draft(project, client)
    answer = confirmed(client, "/api/draft/style/dismiss", {**body, "reason": "on purpose"})
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["dismissed"]["reason"] == "on purpose"
    (found,) = _findings(client)
    assert (found["count"], found["dismissed"]) == (0, 1)
    answer = confirmed(client, "/api/draft/style/restore", body)
    assert answer.status_code == 200, answer.text
    (found,) = _findings(client)
    assert (found["count"], found["dismissed"]) == (1, 0)


@vale_only
@pytest.mark.parametrize(
    "name", ["CLAUDE_CODE_SESSION_ID", "CLAUDECODE", "CHITRAGUPTA_WRITE_SCOPE_FILE"]
)
def test_a_dismissal_on_the_page_is_the_persons_even_when_an_agent_started_the_server(
    project, client, monkeypatch, name
):
    monkeypatch.setenv(name, "s1")
    answer = confirmed(client, "/api/draft/style/dismiss", _styled_draft(project, client))
    assert answer.status_code == 200, answer.text
    (row,) = _dismissed.read(project / STYLED).values()
    assert row["by"] == "person"


@vale_only
def test_a_fix_rewrites_the_draft_and_the_finding_goes(project, client):
    body = _styled_draft(project, client)
    answer = confirmed(client, "/api/draft/style/fix", body)
    assert answer.status_code == 200, answer.text
    assert "obviously" not in (project / STYLED).read_text(encoding="utf-8")
    assert _findings(client) == []


@vale_only
def test_a_fix_says_how_many_places_it_changes_now_and_what_each_becomes(project, client):
    group = _styled_draft(project, client)["id"].split(".")[0]
    added = "\nObviously it holds, and obviously it works.\n"
    (project / STYLED).write_text(DEFECT + added, encoding="utf-8")
    said = confirm(client, "/api/draft/style/fix", {"draft": STYLED, "id": group})
    assert said.status_code == 200, said.text
    assert "changes 2 places in" in said.json()["text"]
    assert said.json()["details"] == [
        "Line 5: “obviously” is deleted: “This is true.”",
        "Line 7: “obviously” is deleted: “Obviously it holds, and it works.”",
    ]


@vale_only
def test_a_single_fix_says_the_words_it_puts_in(project, client):
    text = "# Styled\n\n## One\n\nWe utilize it. It holds.\n"
    (project / STYLED).write_text(text, encoding="utf-8")
    dossier.init(project / STYLED, "survey")
    (found,) = _findings(client)
    body = {"draft": STYLED, "id": found["occurrences"][0]["id"]}
    said = confirm(client, "/api/draft/style/fix", body).json()
    assert "changes 1 place in" in said["text"]
    assert said["details"] == ["Line 5: “utilize” becomes “use”: “We use it.”"]


@vale_only
def test_a_group_fix_names_the_places_it_leaves(project, client):
    text = "# Styled\n\n## One\n\nIt is very very good.\n"
    (project / STYLED).write_text(text, encoding="utf-8")
    dossier.init(project / STYLED, "survey")
    edits = [
        SimpleNamespace(
            edit={"line": 5, "column": 7, "end_column": 11, "text": ""},
            finding={"match": "very"},
            occurrence={"fix": {"kind": "remove"}},
        )
    ]
    plan = style_actions.StyleFixPlan(text, edits, [SimpleNamespace(id="a.1", reason="it meets")])
    with patch.object(style_authored, "plan_style_fix", lambda *_args, **_kwargs: plan):
        said = style_authored.fix_said({"draft": STYLED, "id": "a", "with_": None})
    assert said.details == (
        "Line 5: “very” is deleted: “It is very good.”",
        "One place stays as it is: it meets.",
    )


@vale_only
def test_a_finding_of_another_language_is_dismissed_in_that_language(project, client):
    text = "# Styled\n\n## One\n\nThe colour is right.\n"
    (project / STYLED).write_text(text, encoding="utf-8")
    dossier.init(project / STYLED, "survey")

    def found(**query):
        params = {"drafts": STYLED, **query}
        answer = client.get("/api/draft/style", params=params, headers=AUTH).json()
        return answer["drafts"][0]

    american = {"language": "en-US"}
    (finding,) = found(**american)["findings"]
    body = {"draft": STYLED, "id": finding["occurrences"][0]["id"]}
    assert confirmed(client, "/api/draft/style/dismiss", body).status_code == 400
    answer = confirmed(client, "/api/draft/style/dismiss", {**body, **american})
    assert answer.status_code == 200, answer.text
    own = found()
    assert (own["findings"], own["lapsed"]) == ([], [])
    assert found(**american)["findings"][0]["dismissed"] == 1
    assert confirmed(client, "/api/draft/style/restore", body).status_code == 200
    assert found(**american)["findings"][0]["dismissed"] == 0


def _refused(client, route, body):
    ask = confirm if route == "fix" else confirmed
    return ask(client, f"/api/draft/style/{route}", body)


@vale_only
def test_an_unknown_id_is_refused_with_the_cores_message(project, client):
    _styled_draft(project, client)
    body = {"draft": STYLED, "id": "ffffff.0000"}
    for route in ("dismiss", "restore", "fix"):
        answer = _refused(client, route, body)
        assert 400 <= answer.status_code < 500, (route, answer.text)
        assert "ffffff.0000" in answer.text


def test_a_missing_draft_is_refused_not_a_server_error(project, client):
    body = {"draft": "content/drafts/dt-overview/gone.md", "id": "abc123.0000"}
    for route in ("dismiss", "fix"):
        answer = _refused(client, route, body)
        assert 400 <= answer.status_code < 500, (route, answer.text)


def test_the_dismiss_confirmation_names_the_finding(project, client):
    said = confirm(client, "/api/draft/style/dismiss", {"draft": SURVEY, "id": "abc.1234"})
    assert said.status_code == 200, said.text
    assert "abc.1234" in said.json()["text"]
