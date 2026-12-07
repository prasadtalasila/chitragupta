import hashlib

import pytest

from chitragupta.core.draft.paper_passages import paper_passages
from tests.webapp._papers import FACTORY, OVERVIEW
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY, SURVEY_DOSSIER, confirm, confirmed

TARGETS = "/api/draft/dossier/pick-targets"
PICK = "/api/draft/dossier/pick"
OUTLINE = f"{SURVEY_DOSSIER}/outline.md"
FRESH = "content/drafts/fresh/notes.md"
HEADING = "2. Keeping the twin true"


def _digest(key, index):
    return hashlib.sha256(paper_passages(key)["passages"][index]["text"].encode()).hexdigest()


def _targets(client, draft=SURVEY):
    answer = client.get(TARGETS, params={"draft": draft}, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _pick(client, draft=SURVEY, heading=HEADING, key=OVERVIEW, index=1, **changed):
    body = {
        "draft": draft,
        "heading": heading,
        "citekey": key,
        "passage": index,
        "digest": _digest(key, index) if key == OVERVIEW else "0" * 64,
        "expect": _targets(client, draft)["expect"],
        **changed,
    }
    return client.post(PICK, json=body, headers=HEADERS)


def test_the_targets_of_a_draft_with_no_outline_are_its_headings_and_say_the_skeleton_comes(
    project, client
):
    found = _targets(client)
    targets = found["targets"]
    assert (targets["dossier"], targets["outline_exists"], targets["draft_exists"]) == (
        True,
        False,
        True,
    )
    assert targets["sections"][1]["heading"] == HEADING
    assert len(found["expect"]) == 64
    assert found["undossiered"] == ["content/drafts/twin-basics/ch-staleness.md"]


def test_the_targets_with_no_draft_list_only_the_files_with_no_dossier(project, client):
    answer = client.get(TARGETS, headers=HEADERS)
    assert answer.json() == {
        "targets": None,
        "expect": None,
        "undossiered": ["content/drafts/twin-basics/ch-staleness.md"],
    }


def test_a_pick_on_a_draft_with_no_outline_writes_the_skeleton_and_files_it(project, client):
    answer = _pick(client)
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert (found["added"], found["skeleton"], found["section"]) == (True, True, 2)
    text = (project / OUTLINE).read_text("utf-8")
    passage = paper_passages(OVERVIEW)["passages"][1]
    assert (
        f"## {HEADING}\n\npicks:\n- `{OVERVIEW}`, p. {passage['page']}: {passage['text']}\n" in text
    )
    assert found["expect"] == _targets(client)["expect"]


def test_a_pick_answers_its_command_and_notes_but_not_its_verb_or_version(project, client):
    found = _pick(client).json()
    assert found["command"].startswith("python -m chitragupta.draft dossier pick ")
    assert isinstance(found["notes"], list)
    assert not {"verb", "version", "view"} & found.keys()


def test_a_second_pick_never_regenerates_and_a_duplicate_adds_nothing(project, client):
    _pick(client)
    first = (project / OUTLINE).read_text("utf-8")
    again = _pick(client)
    assert (again.json()["added"], again.json()["skeleton"]) == (False, False)
    assert (project / OUTLINE).read_text("utf-8") == first
    other = _pick(client, heading="5. Gaps", index=3)
    assert other.json()["added"] is True
    assert (project / OUTLINE).read_text("utf-8").startswith(first.split("\n## 3.")[0])


def test_an_existing_outline_is_never_overwritten_and_gains_a_heading(project, client):
    (project / OUTLINE).write_text("# Mine\n\n## Own\n\nbrief: kept\n", encoding="utf-8")
    answer = _pick(client, heading="New heading")
    assert answer.json()["skeleton"] is False
    assert (
        (project / OUTLINE)
        .read_text("utf-8")
        .startswith("# Mine\n\n## Own\n\nbrief: kept\n\n## New heading\n")
    )


def test_a_pick_for_an_outline_with_no_draft_files_it_there(project, client):
    (project / OUTLINE).write_text("# Plan\n\n## Own\n\nbrief: kept\n", encoding="utf-8")
    (project / SURVEY).unlink()
    answer = _pick(client, heading="Own")
    assert answer.status_code == 200, answer.text
    assert answer.json()["section"] == 1


def test_a_pick_with_no_dossier_is_404_and_writes_nothing(project, client):
    (project / FRESH).parent.mkdir(parents=True)
    (project / FRESH).write_text("# Notes\n\n## One\n", encoding="utf-8")
    assert _targets(client, FRESH)["targets"]["dossier"] is False
    before = tree_state(project)
    answer = _pick(client, draft=FRESH, heading="One")
    assert answer.status_code == 404
    assert answer.json()["refusal"]["message"] == f"No dossier for `{FRESH}`. Create one first."
    assert tree_state(project) == before


def test_with_neither_outline_nor_draft_a_pick_is_409(project, client):
    (project / SURVEY).unlink()
    answer = _pick(client)
    assert answer.status_code == 409
    assert (
        answer.json()["refusal"]["message"] == "There is no outline and no draft to build one from."
    )


@pytest.mark.parametrize(
    "changed, status, message",
    [
        ({"digest": "0" * 64}, 409, "The paper's text changed since it was shown; open it again."),
        (
            {"expect": "0" * 64},
            409,
            "This changed after you confirmed it. Look again before you go on.",
        ),
        ({"passage": 99}, 404, f"{OVERVIEW} has no passage 99."),
    ],
)
def test_a_pick_the_page_cannot_back_is_refused_and_writes_nothing(
    project, client, changed, status, message
):
    before = tree_state(project)
    answer = _pick(client, **changed)
    assert answer.status_code == status
    assert answer.json()["refusal"]["message"] == message
    assert tree_state(project) == before


def test_a_whole_page_is_not_quotable(project, client):
    digest = hashlib.sha256(paper_passages(FACTORY)["passages"][0]["text"].encode()).hexdigest()
    answer = _pick(client, key=FACTORY, index=0, digest=digest)
    assert answer.status_code == 400
    assert answer.json()["refusal"]["message"] == "A whole page is not quotable."


@pytest.mark.parametrize("field", ["span", "page", "text"])
def test_the_body_takes_no_text_of_the_passage(project, client, field):
    answer = _pick(client, **{field: "browser text"})
    assert answer.status_code == 422


def test_a_draft_outside_the_drafts_folder_is_refused(project, client):
    assert client.get(TARGETS, params={"draft": "papers/x.md"}, headers=HEADERS).status_code == 422
    assert (
        client.get(TARGETS, params={"draft": SURVEY, "x": "1"}, headers=HEADERS).status_code == 422
    )


def test_the_outline_from_the_draft_route_writes_the_skeleton_once(project, client):
    answer = confirmed(client, "/api/draft/dossier/skeleton", {"draft": SURVEY})
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["outline"] == OUTLINE
    again = confirm(client, "/api/draft/dossier/skeleton", {"draft": SURVEY})
    assert again.status_code == 409
    assert "is never regenerated" in again.json()["refusal"]["message"]


def test_create_dossier_from_the_pick_then_pick(project, client):
    (project / FRESH).parent.mkdir(parents=True)
    (project / FRESH).write_text("# Notes\n\n## One\n", encoding="utf-8")
    made = confirmed(client, "/api/draft/dossier/init", {"draft": FRESH, "genre": "survey"})
    assert made.status_code == 200, made.text
    assert "scope.md" in made.json()["payload"]["created"]
    assert _pick(client, draft=FRESH, heading="One").json()["skeleton"] is True
    outlined = confirmed(
        client, "/api/draft/dossier/init/outline", {"draft": FRESH, "genre": "survey"}
    )
    assert outlined.status_code == 200, outlined.text
