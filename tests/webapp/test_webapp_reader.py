import json
from pathlib import Path

import pytest

from chitragupta.core.draft.dossier import READER_JSON, dossier_dir
from chitragupta.core.review.reader import build_reader, build_reader_brief
from tests.core.review.reader_kit import hand_over, made_card, wording
from tests.kits.cards import CARD
from tests.webapp._tree import tree_state
from tests.webapp.authored import (
    HEADERS,
    SURVEY,
    check_bound_save,
    confirm,
    confirm_as_text,
    confirmed,
    query_for,
)
from tests.webapp.conftest import AUTH

READER = "/api/review/reader"
KNOWS, FORGETS = f"{READER}/knows", f"{READER}/forgets"
CARDS = CARD.replace("broker\n- message queue", "digital shadow")
SAID = wording("a digital shadow", term="digital shadow")
HOSTILE = ["a/b", "..", "a\x00b", "\ud800", "x" * 10_000]


def _filed(card="mine"):
    hand_over(Path(SURVEY), [SAID])
    return build_reader(Path(SURVEY), card=card, formats=("md",))


@pytest.fixture
def read(project):
    made_card("mine", CARDS)
    return _filed()


def _as_sent(payload):
    return json.loads(json.dumps(payload))


def _get(client, path="", **params):
    return client.get(READER + path, params={"draft": SURVEY, **params}, headers=AUTH)


def test_the_report_is_the_builders_payload(read, client):
    answer = _get(client)
    assert answer.status_code == 200, answer.text
    assert answer.json() == _as_sent(build_reader(Path(SURVEY)))
    assert [f["quote"] for f in answer.json()["findings"]] == ["a digital shadow"]


def test_a_draft_nobody_has_read_for_is_404(project, client):
    answer = _get(client)
    assert answer.status_code == 404


def test_a_handover_waiting_is_never_taken_in_and_nothing_is_written(read, client):
    hand_over(Path(SURVEY), [wording("digital twin", term="digital twin")])
    waiting = (dossier_dir(Path(SURVEY)) / READER_JSON).read_bytes()
    before = tree_state(Path.cwd())
    answer = _get(client)
    assert answer.status_code == 200
    assert [f["quote"] for f in answer.json()["findings"]] == ["a digital shadow"]
    assert (dossier_dir(Path(SURVEY)) / READER_JSON).read_bytes() == waiting
    assert tree_state(Path.cwd()) == before


def test_a_waiting_handover_with_no_report_is_still_404_and_still_waiting(project, client):
    made_card("mine", CARDS)
    hand_over(Path(SURVEY), [SAID])
    assert _get(client).status_code == 404
    assert (dossier_dir(Path(SURVEY)) / READER_JSON).is_file()


@pytest.mark.parametrize("extra", [{"card": "mine"}, {"knows": "x"}, {"write": "1"}])
def test_the_report_takes_no_card_and_marks_nothing(read, client, extra):
    assert _get(client, **extra).status_code in (400, 422)


def test_the_brief_is_the_builders_payload(read, client):
    answer = _get(client, "/brief", card="mine")
    assert answer.status_code == 200, answer.text
    assert answer.json() == _as_sent(build_reader_brief(Path(SURVEY), card="mine"))
    alone = _get(client, "/brief", card="mine", alone="true")
    assert alone.json() == _as_sent(build_reader_brief(Path(SURVEY), card="mine", alone=True))


def test_the_brief_needs_a_card_that_is_there_and_clean(read, client):
    assert _get(client, "/brief").status_code == 422
    assert _get(client, "/brief", card="nope").status_code == 404
    made_card("broken", "# Mine\n\n## Use freely\n- calculus\n")
    assert _get(client, "/brief", card="broken").status_code == 400


@pytest.mark.parametrize("card", HOSTILE)
def test_a_hostile_card_name_is_a_400_on_the_brief(read, client, card):
    query = query_for(("draft", SURVEY), ("card", card))
    assert client.get(f"{READER}/brief?{query}", headers=AUTH).status_code == 400


def _knows(client, finding, **more):
    return confirmed(client, KNOWS, {"draft": SURVEY, "card": "mine", "knows": finding, **more})


def _scope():
    return dossier_dir(Path(SURVEY)) / "scope.md"


def test_a_word_is_marked_and_taken_off_each_with_one_confirmation(read, client):
    before, one = _scope().read_bytes(), read["findings"][0]["id"]
    asked = {"draft": SURVEY, "card": "mine", "knows": one}
    said = confirm(client, KNOWS, asked).json()
    assert SURVEY in said["text"] and "No card is changed" in said["text"]
    answer = _knows(client, one)
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["settled"][one]["by"] == "draft"
    assert _get(client).json()["settled"][one]["by"] == "draft"
    assert b"### mine" in _scope().read_bytes()
    body = {"draft": SURVEY, "card": "mine", "forgets": "digital shadow"}
    said = confirm(client, FORGETS, body).json()["text"]
    assert said == f"`digital shadow` then no longer counts as known to Mine in `{SURVEY}`."
    assert confirmed(client, FORGETS, body).json()["payload"]["settled"] == {}
    assert _scope().read_bytes() == before
    assert confirmed(client, FORGETS, body).status_code == 404


def test_a_chapters_word_is_asked_about_by_its_title(project, client):
    chapter = "content/drafts/twin-basics/ch-staleness.md"
    body = {"draft": chapter, "card": "draft-reader", "forgets": "broker"}
    assert confirm(client, FORGETS, {**body, "forgets": "a {b}"}).json()["text"] == (
        "`a {b}` then no longer counts as known to this draft's reader in Synchronisation and "
        f"staleness (`{chapter}`) and in the chapters after it."
    )


def test_a_scope_that_moved_after_the_confirmation_is_left_as_it_is(read, client):
    body = {"draft": SURVEY, "card": "mine", "knows": read["findings"][0]["id"]}
    expect = confirm(client, KNOWS, body).json()["expect"]
    _scope().write_text("# Scope\n\n## Reader\n\nMine.\n", encoding="utf-8")
    answer = client.post(KNOWS, json={**body, "expect": expect}, headers=HEADERS)
    assert answer.status_code == 409
    assert _scope().read_text(encoding="utf-8") == "# Scope\n\n## Reader\n\nMine.\n"


@pytest.mark.parametrize("name", HOSTILE)
def test_a_hostile_card_is_a_400_on_both(read, client, name):
    for path, more in ((KNOWS, {"knows": "a"}), (FORGETS, {"forgets": "a"})):
        answer = confirm_as_text(client, path, {"draft": SURVEY, "card": name, **more})
        assert answer.status_code == 400, answer.text


@pytest.mark.parametrize("word", ["a\ud800", "a\x00", "", " ", "x" * 2001])
def test_a_word_no_file_could_hold_is_refused(read, client, word):
    body = {"draft": SURVEY, "card": "mine", "forgets": word}
    assert confirm_as_text(client, FORGETS, body).status_code == 400


@pytest.mark.parametrize("path, more", [(KNOWS, {"knows": "a"}), (FORGETS, {"forgets": "a"})])
def test_neither_is_done_in_a_draft_the_agent_holds(read, client, monkeypatch, path, more):
    body = {"draft": SURVEY, "card": "mine", **more}
    expect = confirm(client, path, body).json()["expect"]

    def save():
        return client.post(path, json={**body, "expect": expect}, headers=HEADERS)

    check_bound_save(client, monkeypatch, True, 409, save)


def test_the_brief_is_given_for_the_drafts_own_reader(read, client):
    answer = _get(client, "/brief", card="draft-reader")
    assert answer.status_code == 200, answer.text
    assert answer.json()["text"].startswith("# This draft's reader")


def test_the_scope_page_shows_and_saves_the_words_as_they_are(read, client):
    _knows(client, read["findings"][0]["id"])
    held = _scope().read_bytes()
    asked = {"draft": SURVEY, "name": "scope.md"}
    shown = client.get("/api/draft/dossier/file", params=asked, headers=AUTH).json()
    assert "### mine" in shown["text"]
    sent = {**asked, "text": shown["text"], "expect": shown["expect"]}
    saved = client.post("/api/draft/dossier/file", json=sent, headers=HEADERS)
    assert saved.status_code == 200 and _scope().read_bytes() == held
    _knows(client, read["findings"][0]["id"])
    sent = {**sent, "expect": shown["expect"], "text": "mine"}
    marked = _scope().read_bytes()
    confirmed(client, FORGETS, {"draft": SURVEY, "card": "mine", "forgets": "digital shadow"})
    after = _scope().read_bytes()
    assert after != marked
    refused = client.post("/api/draft/dossier/file", json=sent, headers=HEADERS)
    assert refused.json()["refusal"]["reason"] == "changed" and _scope().read_bytes() == after
