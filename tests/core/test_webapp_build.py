import os

from chitragupta.core import config
from chitragupta.core import webapp_build


def _built(app_dir):
    app_dir.mkdir(parents=True, exist_ok=True)
    (app_dir / "index.html").write_text("<!doctype html>\n", encoding="utf-8")
    return app_dir


def _checkout(root):
    (root / "frontend").mkdir(parents=True)
    (root / "frontend" / "package.json").write_text("{}\n", encoding="utf-8")
    return root / "frontend"


def _age(path, seconds):
    stamp = path.stat().st_mtime + seconds
    os.utime(path, (stamp, stamp))


def test_the_app_is_where_the_frontend_build_writes_it():
    assert webapp_build.APP_DIR == config.PACKAGE_ROOT.parent / "assets" / "webapp" / "app"
    assert webapp_build.FRONTEND_DIR == config.PACKAGE_ROOT.parent / "frontend"


def test_this_repository_is_a_checkout():
    assert webapp_build.is_checkout()


def test_a_directory_without_a_frontend_manifest_is_not_a_checkout(tmp_path, monkeypatch):
    (tmp_path / "frontend").mkdir()
    monkeypatch.setattr(webapp_build, "FRONTEND_DIR", tmp_path / "frontend")
    assert not webapp_build.is_checkout()


def test_a_built_app_needs_no_message(tmp_path):
    assert webapp_build.missing_build_message(_built(tmp_path / "app")) is None


def test_a_checkout_without_a_build_names_the_command(tmp_path, monkeypatch):
    frontend = _checkout(tmp_path)
    monkeypatch.setattr(webapp_build, "FRONTEND_DIR", frontend)
    (tmp_path / "app").mkdir()
    message = webapp_build.missing_build_message(tmp_path / "app")
    assert str(tmp_path / "app") in message
    assert str(frontend) in message
    assert "npm ci --ignore-scripts && npm run build" in message
    assert "PyPI" not in message


def test_an_installed_package_without_a_build_names_pypi(tmp_path, monkeypatch):
    monkeypatch.setattr(webapp_build, "FRONTEND_DIR", tmp_path / "frontend")
    message = webapp_build.missing_build_message(tmp_path / "app")
    assert str(tmp_path / "app") in message
    assert "pip install --force-reinstall chitragupta-cli" in message
    assert "PyPI" in message
    assert "git URL" in message
    assert "npm" not in message


def test_a_build_newer_than_every_source_is_fresh(tmp_path):
    source = tmp_path / "src" / "views"
    source.mkdir(parents=True)
    (source / "View.vue").write_text("x", encoding="utf-8")
    _age(source / "View.vue", -60)
    assert not webapp_build.stale_build(_built(tmp_path / "app"), tmp_path / "src")


def test_a_source_newer_than_the_build_is_stale(tmp_path):
    app = _built(tmp_path / "app")
    _age(app / "index.html", -60)
    source = tmp_path / "src" / "views"
    source.mkdir(parents=True)
    (source / "View.vue").write_text("x", encoding="utf-8")
    assert webapp_build.stale_build(app, tmp_path / "src")


def test_the_generated_api_types_never_make_the_build_stale(tmp_path):
    app = _built(tmp_path / "app")
    _age(app / "index.html", -60)
    generated = tmp_path / "src" / "api" / "generated"
    generated.mkdir(parents=True)
    (generated / "doctor.ts").write_text("x", encoding="utf-8")
    assert not webapp_build.stale_build(app, tmp_path / "src")
    (tmp_path / "src" / "api" / "client.ts").write_text("x", encoding="utf-8")
    assert webapp_build.stale_build(app, tmp_path / "src")
