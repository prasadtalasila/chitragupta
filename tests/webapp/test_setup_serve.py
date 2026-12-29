import pytest

from chitragupta.core import runlock, settings, webapp_build, webapp_runtime
from chitragupta.core.policy import guard
from chitragupta.core.refusals import WriteScopeRefused
from chitragupta.webapp import _server
from chitragupta.webapp.setup import serve as setup_serve
from tests.conftest import run_python


@pytest.fixture(name="project")
def fixture_project(tmp_path, monkeypatch):
    for setting in settings.SETTINGS:
        monkeypatch.delenv(setting.env, raising=False)
    monkeypatch.delenv("CONFIG_PATH", raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root, build = tmp_path / "project", tmp_path / "app"
    root.mkdir()
    build.mkdir()
    (root / "config.toml").write_text("", encoding="utf-8")
    (build / "setup.html").write_text("x", encoding="utf-8")
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(root))
    monkeypatch.setattr(webapp_build, "APP_DIR", build)
    return root


@pytest.fixture(name="served")
def fixture_served(monkeypatch):
    seen = []

    def fake(app, sock, on_started=None, on_stopping=()):
        seen.append(app)

    monkeypatch.setattr(_server, "serve", fake)
    return seen


def start(**options):
    return setup_serve.serve(**{"port": 0, "open_browser": False, "reconfigure": False} | options)


def refused(capsys, words, **options):
    assert start(**options) == 2
    assert words in capsys.readouterr().err


def test_it_serves_with_a_token_and_cleans_up(project, served, capsys):
    assert start() == 0
    assert len(served) == 1
    assert "#token=" in capsys.readouterr().out
    folder = webapp_runtime.folder(project)
    assert not (folder / "server.json").exists() and not (folder / "open.html").exists()


def test_it_starts_with_only_the_example_and_no_config(project, served):
    (project / "config.toml").rename(project / "config.toml.example")
    assert start() == 0


def test_an_agent_is_refused(project, served, monkeypatch, capsys):
    def refuse(_verb):
        raise WriteScopeRefused("not for an agent")

    monkeypatch.setattr(guard, "refuse_always", refuse)
    assert start() != 0
    assert "not for an agent" in capsys.readouterr().err and served == []


def test_outside_a_project_it_names_init(project, served, monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(tmp_path / "bare"))
    refused(capsys, "chitragupta init")


def test_config_path_is_refused(project, served, monkeypatch, capsys):
    monkeypatch.setenv("CONFIG_PATH", "elsewhere.toml")
    refused(capsys, "CONFIG_PATH")


def test_invalid_toml_is_refused(project, served, capsys):
    (project / "config.toml").write_text("[bib]\npath = \n", encoding="utf-8")
    refused(capsys, "line 2")


def test_a_running_webapp_is_refused(project, served, capsys):
    folder = webapp_runtime.folder(project)
    folder.mkdir(parents=True)
    with runlock.pipeline_lock(folder / webapp_runtime.LOCK_FILE):
        refused(capsys, "running")
    assert served == []


def test_a_missing_build_is_refused(project, served, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(webapp_build, "APP_DIR", tmp_path / "none")
    refused(capsys, "built")


def test_after_a_ledger_it_needs_reconfigure(project, served, capsys):
    (project / "content").mkdir()
    (project / "content" / "ledger.sqlite").touch()
    refused(capsys, "--reconfigure")
    assert start(reconfigure=True) == 0


def test_after_a_save_it_needs_reconfigure(project, served, capsys):
    assert start() == 0
    setup_serve.finish(webapp_runtime.folder(project))
    refused(capsys, "--reconfigure")


def test_finishing_asks_the_server_to_stop(project, monkeypatch):
    asked = []
    monkeypatch.setattr(_server, "request_stop", lambda: asked.append(1))
    folder = webapp_runtime.folder(project)
    folder.mkdir(parents=True)
    setup_serve.finish(folder)
    assert asked == [1] and (folder / "setup.done").is_file()


def test_setup_never_loads_the_configuration(tmp_path):
    script = (
        "import sys\n"
        "from chitragupta.cli import webapp\n"
        "from chitragupta.webapp.setup import app, serve\n"
        "print('chitragupta.core.config' in sys.modules)"
    )
    assert run_python("-c", script, check=True).stdout.strip() == "False"


def test_reconfigure_still_refuses_invalid_toml(project, served, capsys):
    (project / "config.toml").write_text("[bib]\npath = \n", encoding="utf-8")
    refused(capsys, "line 2", reconfigure=True)
    assert served == []
