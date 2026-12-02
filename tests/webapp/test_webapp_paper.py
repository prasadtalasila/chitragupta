import os

import pytest
from fastapi.testclient import TestClient

from chitragupta.core import envelope
from chitragupta.core.draft import paper_passages as builder
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import paper
from chitragupta.webapp._app import build_app
from tests.document_schemas import mismatch
from tests.webapp._papers import FACTORY, INTEROP, KEYS, OVERVIEW, SOURCES, TITLES, seed
from tests.webapp._tree import tree_state

PORT = 8123
TOKEN = "t" * 43
AUTH = {"Authorization": f"Bearer {TOKEN}"}
PAST = 1_600_000_000


@pytest.fixture
def client(app_dir, sessions):
    app = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}") as found:
        yield found


@pytest.fixture
def papers(isolated_config, monkeypatch, tmp_path):
    seed(tmp_path, monkeypatch)
    return isolated_config


def _get(client, citekey):
    return client.get("/api/paper", params={"citekey": citekey}, headers=AUTH)


@pytest.mark.usefixtures("papers")
@pytest.mark.parametrize("citekey", KEYS)
def test_each_rung_answers_what_the_core_returns(client, citekey):
    response = _get(client, citekey)
    assert response.status_code == 200
    body = response.json()
    assert body == builder.paper_passages(citekey)
    assert body["source"] == SOURCES[citekey]
    assert body["title"] == TITLES[citekey]
    assert mismatch(body, "api/paper") is None


@pytest.mark.usefixtures("papers")
def test_the_empty_paper_carries_the_ladders_reason(client):
    body = _get(client, INTEROP).json()
    assert body["passages"] == []
    assert body["reason"] == "status is parse_failed -- no current parsed text"


@pytest.mark.usefixtures("papers")
def test_a_key_with_url_meaningful_characters_reaches_the_core_unchanged(client, monkeypatch):
    seen = []
    monkeypatch.setattr(paper, "paper_passages", lambda key: seen.append(key) or {})
    _get(client, ":+.%2F/ x")
    assert seen == [":+.%2F/ x"]


def _refusal(response):
    assert mismatch(response.json(), "api/refusal") is None
    return response.status_code, response.json()["refusal"]


@pytest.mark.usefixtures("papers")
@pytest.mark.parametrize("citekey", ["..", "a/b", "CON"])
def test_an_unsafe_key_is_400_in_the_cores_words(client, citekey):
    status, refusal = _refusal(_get(client, citekey))
    assert status == 400
    assert refusal["reason"] == "usage"
    assert "is not a usable citekey" in refusal["message"]
    assert refusal["exit_code"] == 2


def test_an_unknown_key_is_404(client, isolated_config, monkeypatch, tmp_path):
    seed(tmp_path, monkeypatch, keys=(OVERVIEW,))
    assert _refusal(_get(client, FACTORY)) == (
        404,
        {"reason": "not_found", "message": f"{FACTORY} is not in the corpus", "exit_code": 1},
    )


@pytest.mark.usefixtures("isolated_config")
def test_no_ledger_is_409(client):
    status, refusal = _refusal(_get(client, OVERVIEW))
    assert (status, refusal["reason"]) == (409, "no_ledger")
    assert "corpus sync" in refusal["message"]


@pytest.mark.usefixtures("stale_ledger")
def test_a_stale_ledger_is_409(client):
    assert _refusal(_get(client, OVERVIEW))[1]["reason"] == "stale_ledger"
    assert _get(client, OVERVIEW).status_code == 409


def test_an_unreadable_ledger_is_503(client, isolated_config):
    isolated_config.CONTENT_DIR.mkdir(parents=True)
    isolated_config.LEDGER_PATH.write_bytes(b"not a database, just bytes" * 40)
    status, refusal = _refusal(_get(client, OVERVIEW))
    assert (status, refusal["reason"]) == (503, "unreadable_ledger")


def test_a_refusal_raised_with_an_envelope_is_its_whole_document(client, monkeypatch):
    def refuse(_key):
        exc = Conflict("held")
        exc.envelope = envelope.envelope("corpus ledger", "corpus ledger")
        exc.notes = ("a note",)
        raise exc

    monkeypatch.setattr(paper, "paper_passages", refuse)
    response = _get(client, OVERVIEW)
    assert response.status_code == 409
    assert response.json() == {
        **envelope.envelope("corpus ledger", "corpus ledger"),
        "refusal": {"reason": "conflict", "message": "held", "exit_code": 1},
        "notes": ["a note"],
    }
    assert mismatch(response.json(), "refusal") is None
    assert mismatch(response.json(), "api/refusal") is not None


@pytest.mark.parametrize(
    "params",
    [{}, {"citekey": ""}, {"citekey": "k" * (paper.MAX_CITEKEY + 1)}],
)
def test_a_missing_empty_or_over_long_key_is_422(client, params, monkeypatch):
    monkeypatch.setattr(paper, "paper_passages", lambda key: pytest.fail(key))
    assert client.get("/api/paper", params=params, headers=AUTH).status_code == 422


def _freeze(root):
    for path in sorted(root.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        os.utime(path, (PAST, PAST))
    os.utime(root, (PAST, PAST))


def test_reading_every_paper_changes_nothing_in_the_project(client, papers, tmp_path):
    _freeze(tmp_path)
    before = tree_state(tmp_path)
    for citekey in [*KEYS, *KEYS, "..", "a/b"]:
        assert _get(client, citekey).status_code in {200, 400}
    assert tree_state(tmp_path) == before


def test_an_unknown_key_changes_nothing(client, isolated_config, monkeypatch, tmp_path):
    seed(tmp_path, monkeypatch, keys=(OVERVIEW,))
    _freeze(tmp_path)
    before = tree_state(tmp_path)
    assert _get(client, FACTORY).status_code == 404
    assert tree_state(tmp_path) == before


def test_a_project_with_no_ledger_is_left_byte_identical(client, isolated_config, tmp_path):
    isolated_config.CONTENT_DIR.mkdir(parents=True)
    _freeze(tmp_path)
    before = tree_state(tmp_path)
    assert _get(client, OVERVIEW).status_code == 409
    assert _get(client, OVERVIEW).status_code == 409
    assert tree_state(tmp_path) == before
    assert not isolated_config.LEDGER_PATH.exists()
