import pytest
from fastapi.testclient import TestClient

from chitragupta.webapp._app import build_app
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY
from tests.webapp.conftest import AUTH, PORT, TOKEN

BASE = f"http://127.0.0.1:{PORT}"
PDF = b"%PDF-1.7\n%%EOF\n"
ARCHIVE = "drafts-dt-overview-2026-12-04.tar.gz"


@pytest.fixture
def outputs(root):
    content = root / "content"
    for relative, data in {
        "rendered/dt/survey.pdf": PDF,
        "rendered/dt/survey.docx": b"PK\x03\x04",
        "rendered/dt/survey.tex": b"\\section{A}\n",
        "review/dt/survey.agenda.md": b"# Agenda\n",
        "review/dt/survey.agenda.json": b"{}\n",
        "rendered/dt/figures/flow.look.png": b"\x89PNG",
        "rendered/dt/odd.bin": b"\x00",
        "rendered/dt/figures/photo.jpg": b"\xff\xd8",
        "rendered/dt/figures/photo.jpeg": b"\xff\xd8",
        "rendered/dt/figures/plot.svg": b"<svg/>",
        "rendered/dt/figures/SHOT.JPG": b"\xff\xd8",
        "drafts/dt/survey.md": b"# Survey\n",
    }.items():
        (content / relative).parent.mkdir(parents=True, exist_ok=True)
        (content / relative).write_bytes(data)
    (root / ARCHIVE).write_bytes(b"\x1f\x8b")
    (root / "config.toml").write_text("x = 1\n", encoding="utf-8")
    (root / "drafts-notes.txt").write_text("x\n", encoding="utf-8")
    (root / "nested").mkdir()
    (root / "nested" / ARCHIVE).write_bytes(b"\x1f\x8b")
    return root


@pytest.fixture
def served(outputs, app_dir, sessions):
    app = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    with TestClient(app, base_url=BASE) as client:
        yield client


def _get(client, path, headers=AUTH):
    return client.get("/api/output", params={"path": path}, headers=headers)


@pytest.mark.parametrize(
    "path, media",
    [
        ("content/rendered/dt/survey.pdf", "application/pdf"),
        (
            "content/rendered/dt/survey.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        ("content/rendered/dt/survey.tex", "text/plain; charset=utf-8"),
        ("content/review/dt/survey.agenda.md", "text/plain; charset=utf-8"),
        ("content/review/dt/survey.agenda.json", "application/json"),
        ("content/rendered/dt/figures/flow.look.png", "image/png"),
        ("content/rendered/dt/odd.bin", "application/octet-stream"),
        ("content/rendered/dt/figures/photo.jpg", "image/jpeg"),
        ("content/rendered/dt/figures/photo.jpeg", "image/jpeg"),
        ("content/rendered/dt/figures/plot.svg", "image/svg+xml"),
        ("content/rendered/dt/figures/SHOT.JPG", "image/jpeg"),
        (ARCHIVE, "application/gzip"),
    ],
)
def test_an_output_in_either_mirror_or_the_roots_archive_downloads_with_the_token(
    served, outputs, path, media
):
    response = _get(served, path)
    assert response.status_code == 200
    assert response.content == (outputs / path).read_bytes()
    assert response.headers["content-type"] == media
    name = path.rsplit("/", 1)[-1]
    assert response.headers["content-disposition"] == f'attachment; filename="{name}"'
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in response.headers["content-security-policy"]


def test_an_absolute_path_as_a_payload_gives_it_downloads(served, outputs):
    assert _get(served, str(outputs / "content/rendered/dt/survey.pdf")).content == PDF


def test_no_token_no_file(served):
    assert _get(served, "content/rendered/dt/survey.pdf", headers={}).status_code == 401


@pytest.mark.parametrize(
    "path",
    [
        "content/drafts/dt/survey.md",
        "config.toml",
        "drafts-notes.txt",
        f"nested/{ARCHIVE}",
        "content/rendered/../drafts/dt/survey.md",
        "../outside.pdf",
        "/etc/passwd",
    ],
)
def test_any_other_project_file_is_403(served, path):
    response = _get(served, path)
    assert response.status_code == 403
    assert response.json()["refusal"]["reason"] == "outside_project"


def test_a_link_from_a_mirror_to_a_draft_is_403(served, outputs):
    link = outputs / "content" / "rendered" / "dt" / "link.md"
    link.symlink_to(outputs / "content" / "drafts" / "dt" / "survey.md")
    assert _get(served, "content/rendered/dt/link.md").status_code == 403


@pytest.mark.parametrize("path", ["content/rendered/dt", "content/rendered/dt/gone.pdf"])
def test_a_directory_or_a_missing_file_is_404(served, path):
    response = _get(served, path)
    assert response.status_code == 404
    assert response.json()["refusal"]["reason"] == "not_found"


def test_an_undeclared_key_is_422(served):
    response = served.get("/api/output", params={"path": ARCHIVE, "name": "x"}, headers=AUTH)
    assert response.status_code == 422


@pytest.mark.parametrize(
    "path",
    [
        "/content/rendered/dt/survey.pdf",
        "/survey.pdf",
        f"/{ARCHIVE}",
        "/content/rendered/../rendered/dt/survey.pdf",
        "/%2e%2e/content/rendered/dt/survey.pdf",
        "/..%2fcontent%2frendered%2fdt%2fsurvey.pdf",
    ],
)
def test_the_static_mount_serves_no_output_under_any_spelling(served, path):
    response = served.get(path)
    assert response.status_code == 404 or PDF not in response.content


def test_no_route_writes_into_the_static_mount(served, app_dir):
    before = tree_state(app_dir)
    for path in ("content/rendered/dt/survey.pdf", ARCHIVE, "config.toml"):
        _get(served, path)
    assert tree_state(app_dir) == before


@pytest.mark.parametrize("route", ["/api/draft/diff", "/api/draft/diff/redline"])
def test_a_diff_with_no_change_names_a_report_that_is_served(project, client, route):
    build_dossier_snapshot(SURVEY, "sent")
    answer = client.post(route, json={"draft": SURVEY}, headers=HEADERS)
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert (found["has_changes"], found["redline"]) == (False, None)
    assert found["report_file"] == "content/review/dt-overview/survey.diff.md"
    shown = _get(client, found["report_file"])
    assert shown.status_code == 200 and "No changes." in shown.text


def test_a_redline_that_fails_leaves_the_diffs_report_served(project, client, monkeypatch):
    build_dossier_snapshot(SURVEY, "sent")
    draft = project / SURVEY
    draft.write_text(draft.read_text(encoding="utf-8") + "\nOne more line.\n", encoding="utf-8")
    report = client.post("/api/draft/diff", json={"draft": SURVEY}, headers=HEADERS).json()
    monkeypatch.setenv("PATH", "")
    refused = client.post("/api/draft/diff/redline", json={"draft": SURVEY}, headers=HEADERS)
    assert refused.status_code == 503, refused.text
    assert "Changes since" in _get(client, report["report_file"]).text
