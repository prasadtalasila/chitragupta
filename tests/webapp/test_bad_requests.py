import json

import pytest

from tests.core.review.reader_kit import made_card
from tests.kits.cards import CARD
from tests.webapp.authored import HEADERS, SURVEY, confirm_as_text
from tests.webapp.conftest import AUTH

BAD = "\ud800"
CARDS = "/api/profile/card"
READER = "/api/review/reader/move"


def _post(client, path, body):
    sent = {**HEADERS, "Content-Type": "application/json"}
    return client.post(path, content=json.dumps(body), headers=sent)


def _answered(response):
    assert response.status_code == 422, response.text
    assert response.json()["detail"]
    response.content.decode("utf-8")


DIRECT = [
    (READER, {"draft": BAD, "card": "mine", "move_to": "copy", "expect": "0" * 64}),
    (f"{CARDS}/save", {"name": "mine", "text": CARD, "expect": BAD}),
    (f"{CARDS}/problems", {"text": CARD, BAD: 1}),
    (f"{CARDS}/problems", {"text": CARD, "more": BAD}),
    ("/api/draft/dossier/file", {"draft": SURVEY, "name": "scope.md", "text": "x", BAD: 1}),
]
CONFIRMED = [
    (READER, {"draft": BAD, "card": "mine", "move_to": "copy"}),
    (f"{CARDS}/knows", {"name": "mine", "terms": BAD}),
    (f"{CARDS}/copy", {"name": "mine", "new_name": "yours", BAD: 1}),
    (f"{CARDS}/knows", {"name": "mine", "terms": ["x"], BAD: 1}),
    (f"{CARDS}/delete", {"name": "mine", BAD: 1}),
    (READER, {"draft": SURVEY, "card": "mine", "move_to": "copy", BAD: 1}),
]


@pytest.mark.parametrize("path, body", DIRECT)
def test_a_surrogate_in_a_body_is_a_422_that_can_be_sent(project, client, path, body):
    made_card("mine", CARD)
    _answered(_post(client, path, body))


@pytest.mark.parametrize("path, body", CONFIRMED)
def test_a_surrogate_asked_to_confirm_is_a_422_that_can_be_sent(project, client, path, body):
    made_card("mine", CARD)
    _answered(confirm_as_text(client, path, body))


def test_a_surrogate_in_a_query_key_is_a_422_that_can_be_sent(project, client):
    answer = client.get(f"{CARDS}/show?name=mine&%ED%A0%80=1", headers=AUTH)
    assert answer.status_code == 422
    answer.content.decode("utf-8")


def test_an_error_keeps_its_shape_with_the_text_escaped(project, client):
    answer = _post(client, f"{CARDS}/problems", {"text": CARD, "more": BAD})
    (error,) = answer.json()["detail"]
    assert error["type"] == "extra_forbidden"
    assert error["loc"] == ["body", "more"]
    assert error["input"] == "\\ud800"
