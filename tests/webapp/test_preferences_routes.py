import json

import pytest

from chitragupta.core import config
from chitragupta.core.draft.preferences import build_preferences_list
from tests.core.draft._chosen import chose
from tests.document_schemas import mismatch
from tests.webapp.authored import HEADERS
from tests.webapp.conftest import AUTH

ROUTE = "/api/draft/preferences/"
LIST = ROUTE + "list"
VERY = "p7adf710"

pytestmark = pytest.mark.usefixtures("project")


def post(client, verb, body):
    return client.post(ROUTE + verb, json=body, headers=HEADERS)


def answered(client, verb):
    answer = post(client, verb, {"id": VERY})
    assert answer.status_code == 200, answer.text
    assert mismatch(answer.json(), f"draft preferences {verb}") is None
    return ids(answer.json())


def ids(payload):
    return tuple([row["id"] for row in payload[name]] for name in ("proposals", "preferences"))


def dismissed_often():
    for draft in ("one", "two"):
        chose(draft, "proselint.Very", "very", 3)


def test_the_list_is_the_builders_answer_and_needs_the_token(client):
    dismissed_often()
    answer = client.get(LIST, headers=AUTH)
    assert answer.status_code == 200
    assert answer.json() == build_preferences_list()
    assert ids(answer.json()) == ([VERY], [])
    assert mismatch(answer.json(), "draft preferences list") is None
    assert client.get(LIST).status_code in (401, 403)
    assert not config.PREFERENCES_PATH.exists()


def test_a_list_takes_no_parameter(client):
    assert client.get(LIST, params={"x": "1"}, headers=AUTH).status_code == 422


def test_a_yes_and_a_remove_post_directly_and_answer_the_list(client):
    dismissed_often()
    assert answered(client, "accept") == ([], [VERY])
    assert ids(client.get(LIST, headers=AUTH).json()) == ([], [VERY])
    assert answered(client, "remove") == ([], [])
    assert json.loads(config.PREFERENCES_PATH.read_text("utf-8"))["preferences"] == []


def test_a_not_now_hides_the_proposal(client):
    dismissed_often()
    assert answered(client, "decline") == ([], [])
    (declined,) = json.loads(config.PREFERENCES_PATH.read_text("utf-8"))["declined"]
    assert (declined["id"], declined["count"]) == (VERY, 6)


@pytest.mark.parametrize("verb", ["accept", "decline", "remove"])
@pytest.mark.parametrize(
    "body, status",
    [({"id": "p0000000"}, 404), ({}, 422), ({"id": ""}, 422), ({"id": VERY, "extra": 1}, 422)],
)
def test_a_refused_change_answers_as_the_cli_refuses(client, verb, body, status):
    assert post(client, verb, body).status_code == status
    assert not config.PREFERENCES_PATH.exists()
