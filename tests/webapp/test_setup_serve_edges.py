import os

import pytest

from chitragupta.core import settings, webapp_runtime
from chitragupta.core.runlock import pipeline_lock
from chitragupta.webapp import _launch, _server
from chitragupta.webapp.setup import serve as setup_serve


@pytest.fixture(name="project")
def fixture_project(tmp_path, monkeypatch):
    for one in settings.SETTINGS:
        monkeypatch.delenv(one.env, raising=False)
    monkeypatch.delenv("CONFIG_PATH", raising=False)
    root, build = tmp_path / "project", tmp_path / "app"
    root.mkdir()
    build.mkdir()
    (root / "config.toml").write_text("", encoding="utf-8")
    (build / "setup.html").write_text("x", encoding="utf-8")
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(root))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(setup_serve.webapp_build, "APP_DIR", build)
    monkeypatch.setattr(_server, "serve", lambda *a, **k: None)
    return root


def test_setup_names_a_port_it_cannot_take(project, monkeypatch, capsys):

    def taken(_port):
        raise _server.PortUnavailable(98, "port 1 is not available")

    monkeypatch.setattr(_server, "bind_socket", taken)
    assert setup_serve.serve(port=1, open_browser=False, reconfigure=False) == 2
    assert "choose another --port" in capsys.readouterr().err


def test_setup_opens_the_browser_and_stops_on_ctrl_c(project, monkeypatch):
    opened = []
    monkeypatch.setattr(setup_serve._launch, "open_browser", opened.append)

    def serve(app, sock, on_started=None, on_stopping=()):
        on_started()
        raise KeyboardInterrupt

    monkeypatch.setattr(_server, "serve", serve)
    assert setup_serve.serve(port=0, open_browser=True, reconfigure=False) == 0
    assert len(opened) == 1


def test_setup_is_refused_while_the_lock_is_held(project, monkeypatch, capsys):
    folder = webapp_runtime.folder(project)
    folder.mkdir(parents=True)
    with pipeline_lock(folder / webapp_runtime.LOCK_FILE):
        assert setup_serve.serve(port=0, open_browser=False, reconfigure=False) == 2
    assert "already running" in capsys.readouterr().err


def test_a_server_already_answering_refuses_setup(project, monkeypatch, capsys):
    folder = webapp_runtime.folder(project)
    folder.mkdir(parents=True)
    _launch.write_server_file(folder, 8000, os.getpid())
    monkeypatch.setattr(_server, "serve", lambda *a, **k: pytest.fail("a server started"))
    with pipeline_lock(folder / webapp_runtime.LOCK_FILE):
        assert setup_serve.serve(port=0, open_browser=False, reconfigure=False) == 2
    assert "already running" in capsys.readouterr().err
