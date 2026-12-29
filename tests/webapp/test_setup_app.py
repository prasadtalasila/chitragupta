import tomllib

import pytest
from fastapi.routing import APIRoute
from starlette.testclient import TestClient

from chitragupta.core import settings
from chitragupta.core.settings import available, doctor_report
from chitragupta.webapp.setup import app as setup_app

PORT = 8765
ORIGIN = f"http://127.0.0.1:{PORT}"
AUTH = {"Authorization": "Bearer secret", "Origin": ORIGIN}


@pytest.fixture(name="made")
def fixture_made(tmp_path, monkeypatch):
    for setting in settings.SETTINGS:
        monkeypatch.delenv(setting.env, raising=False)
    monkeypatch.setattr(available, "missing", frozenset)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root, static = tmp_path / "project", tmp_path / "static"
    root.mkdir()
    static.mkdir()
    (static / "setup.html").write_text('<meta content="__CSP_NONCE__">setup', encoding="utf-8")
    done = []
    app = setup_app.build_setup_app(
        port=PORT, token="secret", static_dir=static, root=root, done=lambda: done.append(1)
    )
    return TestClient(app, base_url=ORIGIN), app, root, done


def test_only_the_page_and_the_setup_routes_exist(made):
    _, app, _, _ = made
    paths = {route.path for route in app.app.routes if isinstance(route, APIRoute)}
    assert paths == {"/api/setup", "/api/setup/doctor", "/api/setup/review", "/api/setup/save"}


def test_the_page_carries_a_fresh_nonce(made):
    client, *_ = made
    first, second = client.get("/").text, client.get("/").text
    assert "setup" in first and "__CSP_NONCE__" not in first and first != second


@pytest.mark.parametrize(
    "headers,status",
    [({"Origin": ORIGIN}, 401), (AUTH | {"Origin": "http://evil.test"}, 403)],
)
def test_a_request_without_the_token_or_from_elsewhere_is_refused(made, headers, status):
    client, _, root, _ = made
    response = client.post("/api/setup/save", json={"edits": {}, "stamp": ""}, headers=headers)
    assert response.status_code == status
    assert not (root / "config.toml").exists()


def test_the_state_lists_every_setting_as_text(made):
    client, *_ = made
    state = client.get("/api/setup", headers=AUTH).json()
    assert state["stamp"] == "" and state["unknown"] == []
    rows = {row["name"]: row for row in state["settings"]}
    assert len(rows) == len(settings.SETTINGS)
    assert rows["parser.ocr"]["value"] == "false" and rows["bib.path"]["guided"]


def test_a_review_shows_changes_and_errors_and_writes_nothing(made):
    client, _, root, done = made
    body = {"edits": {"bib.path": "a.bib", "retrieval.b": "9"}}
    review = client.post("/api/setup/review", json=body, headers=AUTH).json()
    assert review["changes"] == [
        {"name": "bib.path", "old": "papers/bibliography.bib", "new": "a.bib"}
    ]
    assert "retrieval.b" in review["errors"] and review["saved"] is False
    assert not (root / "config.toml").exists() and done == []


def test_a_save_writes_and_ends_setup(made):
    client, _, root, done = made
    body = {"edits": {"bib.path": "a.bib"}, "stamp": ""}
    assert client.post("/api/setup/save", json=body, headers=AUTH).json()["saved"] is True
    assert tomllib.loads((root / "config.toml").read_text())["bib"]["path"] == "a.bib"
    assert done == [1]


def test_a_refused_save_says_why_and_does_not_end_setup(made):
    client, _, root, done = made
    body = {"edits": {"retrieval.b": "9"}, "stamp": ""}
    response = client.post("/api/setup/save", json=body, headers=AUTH)
    assert response.status_code >= 400
    assert "retrieval.b" in response.json()["refusal"]["message"]
    assert done == [] and not (root / "config.toml").exists()


def test_an_unknown_body_key_is_refused(made):
    client, *_ = made
    body = {"edits": {}, "stamp": "", "extra": 1}
    assert client.post("/api/setup/save", json=body, headers=AUTH).status_code == 422


def test_a_row_says_whether_the_installation_can_use_it(made, monkeypatch):
    monkeypatch.setattr(available, "missing", lambda: frozenset({"docling", "enrich"}))
    client, *_ = made
    rows = {r["name"]: r for r in client.get("/api/setup", headers=AUTH).json()["settings"]}
    assert rows["parser.ocr"]["requires"] == "docling" and rows["bib.path"]["requires"] is None
    assert rows["parser.backend"]["choices"] == ["pdftotext"]


def test_the_installation_route_gives_doctors_checks(made, monkeypatch):
    monkeypatch.setattr(doctor_report, "run", lambda root: [{"tag": "ok", "message": "fine"}])
    client, *_ = made
    answer = client.get("/api/setup/doctor", headers=AUTH).json()
    assert answer == {"checks": [{"tag": "ok", "message": "fine"}]}
    assert client.get("/api/setup/doctor", headers={"Origin": ORIGIN}).status_code == 401
