import json
from pathlib import Path

import pytest

from chitragupta.core.draft.dossier import READER_JSON, dossier_dir
from chitragupta.core.profile.cards import build_card_copy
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


@pytest.mark.parametrize("extra", [{"card": "mine"}, {"move_to": "x"}, {"write": "1"}])
def test_the_report_takes_no_card_and_no_move(read, client, extra):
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


def _move(client, **more):
    body = {"draft": SURVEY, "card": "mine", "move_to": "copy", **more}
    return confirmed(client, READER + "/move", body)


def test_a_move_gives_the_findings_to_the_copy_after_its_confirmation(read, client):
    build_card_copy("mine", "copy")
    said = confirm(client, READER + "/move", {"draft": SURVEY, "card": "mine", "move_to": "copy"})
    assert said.status_code == 200
    assert "mine" in said.json()["text"] and "copy" in said.json()["text"]
    answer = _move(client)
    assert answer.status_code == 200, answer.text
    cards = {f["card"] for f in answer.json()["payload"]["findings"]}
    assert cards == {"copy"}
    assert _get(client).json()["findings"][0]["card"] == "copy"


def test_a_move_to_a_sample_or_a_card_that_is_not_there_is_refused(read, client):
    assert _move(client, move_to="ece").status_code == 400
    assert _move(client, move_to="nope").status_code == 404


@pytest.mark.parametrize("name", HOSTILE)
def test_a_hostile_name_is_a_400_on_a_move(read, client, name):
    for body in ({"card": name}, {"move_to": name}):
        sent = {"draft": SURVEY, "card": "mine", **body}
        answer = confirm_as_text(client, READER + "/move", sent)
        assert answer.status_code == 400, answer.text


def test_a_move_in_a_draft_the_agent_holds_is_refused(read, client, monkeypatch):
    build_card_copy("mine", "copy")
    body = {"draft": SURVEY, "card": "mine", "move_to": "copy"}
    answer = confirm(client, READER + "/move", body)

    def save():
        return client.post(
            READER + "/move", json={**body, "expect": answer.json()["expect"]}, headers=HEADERS
        )

    check_bound_save(client, monkeypatch, True, 409, save)
