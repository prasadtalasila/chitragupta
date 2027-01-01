import pytest

from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier.known_words import mark_known
from chitragupta.core.draft.scope_md import recorded_card
from chitragupta.webapp._routes import _authored
from tests.core.review.reader_kit import made_card
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY, check_bound_save, confirm, confirmed
from tests.webapp.conftest import AUTH

SET = "/api/draft/dossier/set-card"


@pytest.fixture
def mine(project):
    return made_card("mine")


def _scope(project):
    return dossier_dir(project / SURVEY) / "scope.md"


def _entry(client):
    asked = {"draft": SURVEY, "steps": True}
    answer = client.get("/api/draft/dossier/status", params=asked, headers=AUTH)
    assert answer.status_code == 200, answer.text
    return answer.json()["dossiers"][0]


def _posted(client, said, **body):
    sent = {**body, "expect": said.json()["expect"]}
    return client.post(SET, json=sent, headers=HEADERS)


def _message(answer):
    return answer.json()["refusal"]["message"]


def test_the_card_is_asked_about_then_recorded_and_the_steps_tell_it(mine, project, client):
    before = tree_state(project)
    said = confirm(client, SET, {"draft": SURVEY, "card": "mine"})
    assert said.status_code == 200, said.text
    assert said.json()["title"] == "Set the reader card?"
    assert "Mine" in said.json()["text"] and SURVEY in said.json()["text"]
    assert said.json()["action"] is None
    assert tree_state(project) == before
    assert _entry(client)["card"] is None
    answer = _posted(client, said, draft=SURVEY, card="mine")
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["card"] == "mine"
    assert "- card: mine\n" in _scope(project).read_text("utf-8")
    assert _entry(client)["card"] == "mine"


def test_no_card_takes_the_line_off_and_keeps_the_words(mine, project, client):
    before = _scope(project).read_bytes()
    assert confirmed(client, SET, {"draft": SURVEY, "card": "mine"}).status_code == 200
    said = confirm(client, SET, {"draft": SURVEY, "card": None})
    assert said.json()["title"] == "Take the reader card off?"
    assert said.json()["action"] == "Take it off"
    answer = _posted(client, said, draft=SURVEY, card=None)
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["card"] is None
    assert _scope(project).read_bytes() == before


def test_the_steps_count_the_words_known_under_the_drafts_own_card(mine, project, client):
    mark_known(project / SURVEY, "mine", "sampling rate", "The sampling rate is 1 Hz.")
    mark_known(project / SURVEY, "ece-me", "broker", "A broker stands between.")
    assert _entry(client)["known_words"] == 0
    confirmed(client, SET, {"draft": SURVEY, "card": "mine"})
    assert _entry(client)["known_words"] == 1


@pytest.mark.parametrize(
    ("text", "status", "words"),
    [(None, 404, "no card named `mine`"), ("# Mine\n", 400, "cannot be used")],
)
def test_a_card_that_cannot_be_used_is_refused_before_the_write_and_still_named(
    mine, client, text, status, words
):
    confirmed(client, SET, {"draft": SURVEY, "card": "mine"})
    if text is None:
        mine.unlink()
    else:
        mine.write_text(text, encoding="utf-8")
    said = confirm(client, SET, {"draft": SURVEY, "card": "mine"})
    assert said.status_code == status
    assert words in _message(said)
    assert _entry(client)["card"] == "mine"
    assert confirmed(client, SET, {"draft": SURVEY, "card": "ece-me"}).status_code == 200


@pytest.mark.parametrize("card", ["../etc/passwd", "draft-reader", ""])
def test_a_name_no_card_can_have_is_refused(project, client, card):
    assert confirm(client, SET, {"draft": SURVEY, "card": card}).status_code == 400


def test_the_card_is_never_left_out_unsaid(project, client):
    assert confirm(client, SET, {"draft": SURVEY}).status_code == 422


@pytest.mark.parametrize("edited", ["card", "scope"])
def test_an_edit_made_meanwhile_is_not_written_over(mine, project, client, edited):
    said = confirm(client, SET, {"draft": SURVEY, "card": "mine"})
    path = mine if edited == "card" else _scope(project)
    path.write_text(path.read_text("utf-8") + "\n<!-- mine -->\n", encoding="utf-8")
    answer = _posted(client, said, draft=SURVEY, card="mine")
    assert answer.status_code == 409
    assert _message(answer) == _authored.CHANGED
    assert recorded_card(dossier_dir(project / SURVEY)) is None


def test_it_waits_for_an_agent_writing_the_draft(mine, client, monkeypatch):
    said = confirm(client, SET, {"draft": SURVEY, "card": "mine"})
    check_bound_save(
        client,
        monkeypatch,
        True,
        409,
        lambda: _posted(client, said, draft=SURVEY, card="mine"),
    )
