import re
import typing

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.routing import Mount, Route

from chitragupta.core import config
from chitragupta.webapp._app import NONCE_SLOT, build_app, status_payload
from chitragupta.webapp._middleware import CSP
from chitragupta.webapp._status import StatusPayload
from tests.conftest import REPO_ROOT
from tests.webapp.conftest import INDEX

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
    assert set(response.json()) == {"project", "version", "min_passage_chars"}
    assert response.json()["project"] == config.PROJECT_ROOT.name


def test_status_carries_the_paper_panes_minimum_passage_length(client, monkeypatch):
    monkeypatch.setattr(config, "WEBAPP_MIN_PASSAGE_CHARS", 0)
    assert client.get("/api/status", headers=AUTH).json()["min_passage_chars"] == 0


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


def _nonces(response):
    header = re.findall(r"'nonce-([^']*)'", response.headers["content-security-policy"])
    meta = re.findall(r'<meta name="csp-nonce" content="([^"]*)">', response.text)
    return header, meta


@pytest.mark.parametrize("path", ["/", "/index.html"])
def test_the_page_is_served_without_token_with_its_nonce_filled_in(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    (nonce,), _ = _nonces(response)
    assert response.text == INDEX.replace(NONCE_SLOT, nonce)


@pytest.mark.parametrize("path", ["/", "/index.html", "/?pane=agent"])
def test_each_page_load_gets_a_fresh_nonce_in_the_header_and_the_meta(client, path):
    loads = [_nonces(client.get(path)) for _ in range(3)]
    for header, meta in loads:
        assert header == meta
        assert len(header) == 1
        assert re.fullmatch(r"[A-Za-z0-9_-]{22}", header[0])
    assert len({header[0] for header, _ in loads}) == 3


def test_the_page_allows_styles_by_nonce_and_never_unsafe_inline(client):
    policy = client.get("/").headers["content-security-policy"]
    (nonce,), _ = _nonces(client.get("/"))
    assert "unsafe-inline" not in policy
    assert policy.replace(re.search(r" 'nonce-[^']*'", policy).group(0), "") == CSP
    assert nonce not in policy


def test_the_page_is_never_cached(client):
    assert client.get("/").headers["cache-control"] == "no-store"


def test_static_files_carry_no_nonce(client, app_dir):
    (app_dir / "assets").mkdir()
    (app_dir / "assets" / "x.js").write_text("export {};", encoding="utf-8")
    response = client.get("/assets/x.js")
    assert response.status_code == 200
    assert response.headers["content-security-policy"] == CSP
    assert "no-store" not in response.headers.get("cache-control", "")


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


def test_the_page_template_holds_the_nonce_slot_once():
    template = (REPO_ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert template.count(f'<meta name="csp-nonce" content="{NONCE_SLOT}" />') == 1
    assert template.count(NONCE_SLOT) == 1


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
    pages = [(Route, "/"), (Route, "/index.html")]
    assert [(type(r), r.path) for r in others] == [*pages, (Mount, "")]
    for route in others[:-1]:
        assert route.methods == {"GET", "HEAD"}


@pytest.mark.parametrize(
    ("exc", "told"),
    [
        (PermissionError(13, "denied", "survey.md"), "Permission denied: survey.md."),
        (UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid"), "is not UTF-8 text"),
    ],
)
def test_a_file_problem_in_a_route_is_a_refusal(app, client, exc, told):
    def broken():
        raise exc

    app.app.router.routes.insert(0, APIRoute("/api/broken", broken))
    response = client.get("/api/broken", headers=AUTH)
    assert response.status_code == 422
    assert told in response.json()["refusal"]["message"]


def test_an_unrecognised_error_in_a_route_is_still_raised(app, client):
    def broken():
        raise OSError("a bug")

    app.app.router.routes.insert(0, APIRoute("/api/broken", broken))
    with pytest.raises(OSError, match="a bug"):
        client.get("/api/broken", headers=AUTH)
