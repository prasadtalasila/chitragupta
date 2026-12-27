import json

import pytest

from chitragupta.core.draft.authorship import _files, drain
from chitragupta.core.review.feedback import MAX_TEXT
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY

PLACE, TEXT = "/api/review/feedback/place", "/api/draft/text"
QUOTE = "Trust is behavioural as much as technical."
REWRITE = "Trust is a habit as much as a measurement."
RUN = {"id": "r0123456789ab", "harness": "claude-code", "session": "s1"}
TAKEN = {"id": "aaaa1111", "quote": QUOTE, "text": REWRITE, "run": RUN}


def place(client, quotes, draft=SURVEY):
    return client.post(PLACE, json={"draft": draft, "quotes": quotes}, headers=HEADERS)


def read(client):
    return client.get(TEXT, params={"draft": SURVEY}, headers=HEADERS).json()


def save(client, text, expect, **more):
    body = {"draft": SURVEY, "text": text, "expect": expect, **more}
    return client.post(TEXT, json=body, headers=HEADERS)


def test_a_quote_is_placed_where_the_saved_text_has_it_now(project, client):
    path = project / SURVEY
    path.write_text("A new line.\n\n" + path.read_text("utf-8"), encoding="utf-8")
    before = tree_state(project)
    answer = place(client, {"aaaa1111": QUOTE, "bbbb2222": "It was changed."})
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert found["fingerprint"] == read(client)["expect"]
    (one,) = found["places"]
    lines = path.read_text("utf-8").split("\n")
    assert (one["id"], one["quote"]) == ("aaaa1111", QUOTE)
    assert lines[one["line"] - 1].startswith(QUOTE)
    assert tree_state(project) == before


@pytest.mark.parametrize(
    "quotes",
    [{f"{n:08x}": QUOTE for n in range(201)}, {"../x": QUOTE}, {"aaaa1111": "x" * 4001}],
    ids=["too-many", "bad-id", "too-long"],
)
def test_a_place_out_of_bounds_is_422(project, client, quotes):
    assert place(client, quotes).status_code == 422


@pytest.mark.parametrize(
    "draft,status",
    [("content/drafts/dt-overview/gone.md", 404), ("config.toml", 422)],
)
def test_a_place_on_no_draft_is_refused(project, client, draft, status):
    assert place(client, {"aaaa1111": QUOTE}, draft).status_code == status


def test_a_place_through_a_link_out_of_the_drafts_is_403(project, client, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text(QUOTE, encoding="utf-8")
    (project / "content/drafts/linked.md").symlink_to(outside)
    assert place(client, {"aaaa1111": QUOTE}, "content/drafts/linked.md").status_code == 403


def test_a_save_credits_an_accepted_rewrite_to_its_run(project, client):
    found = read(client)
    text = found["text"].replace(QUOTE, REWRITE)
    assert save(client, text, found["expect"], accepted=[TAKEN]).status_code == 200
    drain(str(project / SURVEY))
    (path,) = _files.journal_files(project / SURVEY)
    entries = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
    (one,) = [entry for entry in entries if "suggestion" in entry]
    assert one["by"]["agent"] == RUN["id"]
    assert (one["suggestion"], one["accepted_by"]) == ("aaaa1111", "person")


def test_a_rewrite_as_long_as_the_core_takes_is_saved_with_its_line_breaks(project, client):
    found = read(client)
    wrapped = REWRITE + "\n  word" * ((MAX_TEXT - len(REWRITE)) // 5)
    text = found["text"].replace(QUOTE, wrapped)
    taken = {**TAKEN, "text": wrapped}
    assert len(" ".join(wrapped.split())) <= MAX_TEXT < len(wrapped)
    assert save(client, text, found["expect"], accepted=[taken]).status_code == 200


@pytest.mark.parametrize(
    "change",
    [
        {"run": {**RUN, "id": "ana"}},
        {"run": {**RUN, "harness": "vim"}},
        {"id": "x"},
        {"text": ""},
        {"more": 1},
    ],
)
def test_an_acceptance_of_another_shape_is_422_and_saves_nothing(project, client, change):
    found = read(client)
    before = tree_state(project)
    answer = save(client, "# Mine\n", found["expect"], accepted=[{**TAKEN, **change}])
    assert answer.status_code == 422
    assert tree_state(project) == before


def revisions(project):
    return (project / "content/dossiers/dt-overview/survey/revisions.md").read_text("utf-8")


def test_a_save_logs_a_rewrite_that_names_its_action(project, client):
    found = read(client)
    text = found["text"].replace(QUOTE, REWRITE)
    before = revisions(project)
    named = {**TAKEN, "action": "tighten", "label": "Tighten"}
    assert save(client, text, found["expect"], accepted=[named]).status_code == 200
    added = revisions(project).removeprefix(before)
    assert "1 rewrite accepted in the webapp" in added
    assert f'- Tighten: "{QUOTE}"' in added


def test_an_old_page_that_names_no_action_logs_nothing(project, client):
    found = read(client)
    before = revisions(project)
    text = found["text"].replace(QUOTE, REWRITE)
    assert save(client, text, found["expect"], accepted=[TAKEN]).status_code == 200
    assert revisions(project) == before


def test_a_log_that_cannot_be_written_does_not_fail_the_save(project, client, monkeypatch, caplog):
    def refuse(*_args):
        raise PermissionError("read-only")

    monkeypatch.setattr("chitragupta.webapp._routes.draft_text.log_accepted", refuse)
    found = read(client)
    text = found["text"].replace(QUOTE, REWRITE)
    named = {**TAKEN, "action": "own", "label": "Own"}
    assert save(client, text, found["expect"], accepted=[named]).status_code == 200
    assert (project / SURVEY).read_text("utf-8") == text
    assert "were not logged" in caplog.text


@pytest.mark.parametrize("change", [{"action": "shout"}, {"label": "x" * 541}])
def test_an_action_or_label_out_of_bounds_is_422(project, client, change):
    found = read(client)
    assert (
        save(client, "# Mine\n", found["expect"], accepted=[{**TAKEN, **change}]).status_code == 422
    )


def test_a_revisions_file_that_is_not_utf8_leaves_its_bytes_and_the_save_answers(
    project, client, caplog
):
    path = project / "content/dossiers/dt-overview/survey/revisions.md"
    path.write_bytes(b"# Revisions\n\xff\xfe caf\xe9\n")
    found = read(client)
    text = found["text"].replace(QUOTE, REWRITE)
    named = {**TAKEN, "action": "tighten", "label": "Tighten"}
    assert save(client, text, found["expect"], accepted=[named]).status_code == 200
    assert path.read_bytes() == b"# Revisions\n\xff\xfe caf\xe9\n"
    assert (project / SURVEY).read_text("utf-8") == text
    assert "were not logged" in caplog.text
