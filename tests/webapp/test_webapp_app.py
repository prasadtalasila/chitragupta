import typing

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.routing import Mount

from chitragupta.core import config
from chitragupta.webapp._app import build_app, status_payload
from chitragupta.webapp._status import StatusPayload

PORT = 8123
TOKEN = "t" * 43
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def app(app_dir, sessions):
    return build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)


@pytest.fixture
def client(app):
    return TestClient(app, base_url=f"http://127.0.0.1:{PORT}")


def test_status_with_token(client):
    response = client.get("/api/status", headers=AUTH)
    assert response.status_code == 200
    assert response.json() == status_payload()
    assert set(response.json()) == {"project", "version"}
    assert response.json()["project"] == config.PROJECT_ROOT.name


def test_status_is_typed_by_the_payload_its_schema_is_generated_from():
    assert typing.get_type_hints(status_payload)["return"] is StatusPayload
    assert set(status_payload()) == set(StatusPayload.__annotations__)


def test_status_has_no_response_model(app):
    (route,) = [r for r in app.app.routes if isinstance(r, APIRoute) and r.path == "/api/status"]
    assert route.response_model is None


def test_status_without_token(client):
    assert client.get("/api/status").status_code == 401


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"])
@pytest.mark.parametrize("headers", [{}, AUTH])
def test_docs_endpoints_absent(client, path, headers):
    assert client.get(path, headers=headers).status_code == 404


def test_debug_off(app):
    assert app.app.debug is False


def test_index_served_without_token(client, app_dir):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.content == (app_dir / "index.html").read_bytes()


@pytest.mark.parametrize(
    "path",
    ["/.vite/manifest.json", "/%2evite/manifest.json", "/assets/.hidden", "/.vite/"],
)
def test_hidden_build_files_are_not_served(client, app_dir, path):
    (app_dir / ".vite").mkdir()
    (app_dir / ".vite" / "manifest.json").write_text('{"x": 1}', encoding="utf-8")
    (app_dir / "assets").mkdir()
    (app_dir / "assets" / ".hidden").write_text("x", encoding="utf-8")
    assert client.get(path).status_code == 404


def test_the_static_directory_has_no_default(sessions):
    with pytest.raises(TypeError, match="static_dir"):
        build_app(port=PORT, token=TOKEN, sessions=sessions)


def test_the_agent_sessions_have_no_default(app_dir):
    with pytest.raises(TypeError, match="sessions"):
        build_app(port=PORT, token=TOKEN, static_dir=app_dir)


@pytest.mark.parametrize(
    "path", ["/../config.toml", "/%2e%2e/config.toml", "/..%2fconfig.toml", "/%2e%2e%2fconfig.toml"]
)
def test_static_traversal_refused(client, path):
    response = client.get(path)
    assert response.status_code != 200 or "[" not in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/api",
        "//api/status",
        "/API/status",
        "/x/../api/status",
        "/%2e%2e/api/status",
        "/api/status/",
        "/api%2fstatus",
    ],
)
def test_api_path_spellings_never_leak_without_the_token(client, path):
    response = client.get(path)
    assert not (response.status_code == 200 and "project" in response.text)


def test_route_census(app, client):
    api_routes = [r for r in app.app.routes if isinstance(r, APIRoute)]
    others = [r for r in app.app.routes if not isinstance(r, APIRoute)]
    assert api_routes
    for route in api_routes:
        assert route.path.startswith("/api/")
        for method in route.methods:
            origin = {"Origin": f"http://127.0.0.1:{PORT}"}
            assert client.request(method, route.path, headers=origin).status_code == 401
    assert [(type(r), r.path) for r in others] == [(Mount, "")]
