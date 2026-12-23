import pytest

from chitragupta.core import config
from chitragupta.core.draft.actions import build_actions_list
from tests.document_schemas import mismatch
from tests.webapp.authored import HEADERS
from tests.webapp.conftest import AUTH

LIST = "/api/draft/actions/list"
SAVE = "/api/draft/actions/save"
DELETE = "/api/draft/actions/delete"

pytestmark = pytest.mark.usefixtures("project")


def post(client, path, body):
    return client.post(path, json=body, headers=HEADERS)


def test_the_list_is_the_builders_answer_and_needs_the_token(client):
    answer = client.get(LIST, headers=AUTH)
    assert answer.status_code == 200
    assert answer.json() == build_actions_list()
    assert mismatch(answer.json(), "draft actions list") is None
    assert client.get(LIST).status_code in (401, 403)


def test_a_list_takes_no_parameter(client):
    assert client.get(LIST, params={"x": "1"}, headers=AUTH).status_code == 422


def test_a_save_and_a_delete_post_directly_and_answer_the_list(client):
    saved = post(client, SAVE, {"name": "Plain", "instruction": "Use plain words."})
    assert saved.status_code == 200, saved.text
    assert mismatch(saved.json(), "draft actions save") is None
    assert saved.json()["actions"][-1]["id"] == "Plain"
    assert config.ACTIONS_PATH.is_file()
    assert client.get(LIST, headers=AUTH).json()["actions"] == saved.json()["actions"]
    gone = post(client, DELETE, {"name": "plain"})
    assert gone.status_code == 200
    assert mismatch(gone.json(), "draft actions delete") is None
    assert [row["id"] for row in gone.json()["actions"]] == ["tighten", "clarify", "ground"]


@pytest.mark.parametrize(
    "path, body, status",
    [
        (SAVE, {"name": "x" * 25, "instruction": "y"}, 400),
        (SAVE, {"name": "own", "instruction": "y"}, 400),
        (SAVE, {"name": "ok", "instruction": "y" * 501}, 400),
        (DELETE, {"name": "nothing"}, 404),
        (SAVE, {"name": "ok"}, 422),
        (SAVE, {"name": "ok", "instruction": "y", "extra": 1}, 422),
        (DELETE, {"name": ""}, 422),
    ],
)
def test_a_refused_change_answers_as_the_cli_refuses(client, path, body, status):
    assert post(client, path, body).status_code == status
    assert not config.ACTIONS_PATH.exists()
