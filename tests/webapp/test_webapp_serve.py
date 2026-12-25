import asyncio
import importlib.util
import os
import socket
import sqlite3
import stat
import sys

import pytest

from chitragupta.core import config, runlock, webapp_build, webapp_runtime
from chitragupta.core.policy import scope
from chitragupta.core.runlock import pipeline_lock
from chitragupta.webapp import _jobs, _launch, _searcher, _server, _spare, serve
from chitragupta.webapp.agent import codex, codex_home, harness, opencode, opencode_home
from chitragupta.webapp.agent import sessions as sessions_module

CLAUDE = harness.Harness("claude", "Claude Code", ("claude",))
CODEX = harness.Harness("codex", "Codex", ("codex",))
OPENCODE = harness.Harness("opencode", "OpenCode", ("opencode",))


def _runtime():
    return _launch.runtime_dir(config.discover_project_root())


def test_outside_a_project_refuses(monkeypatch, capsys):
    monkeypatch.setattr(config, "discover_project_root", lambda: None)
    assert serve.serve(port=0, open_browser=False) == serve.EXIT_REFUSED
    assert "chitragupta init" in capsys.readouterr().err


def test_missing_extra_refuses(monkeypatch, capsys):
    real = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util, "find_spec", lambda name, *a: None if name == "fastapi" else real(name, *a)
    )
    assert serve.missing_extra() == ["fastapi"]
    assert serve.serve(port=0, open_browser=False) == serve.EXIT_REFUSED
    assert "pip install --force-reinstall chitragupta-cli" in capsys.readouterr().err


@pytest.mark.parametrize("checkout, expected", [(True, "npm run build"), (False, "PyPI")])
def test_a_missing_build_refuses_before_any_runtime_file(
    isolated_config, monkeypatch, capsys, tmp_path, checkout, expected
):
    monkeypatch.setattr(webapp_build, "APP_DIR", tmp_path / "empty")
    monkeypatch.setattr(webapp_build, "is_checkout", lambda: checkout)
    monkeypatch.setattr(_server, "bind_socket", lambda port: pytest.fail("bound a socket"))
    assert serve.serve(port=0, open_browser=False) == serve.EXIT_REFUSED
    err = capsys.readouterr().err
    assert expected in err
    assert str(tmp_path / "empty") in err
    assert not webapp_runtime.folder(config.discover_project_root()).exists()


@pytest.fixture
def served(isolated_config, monkeypatch, app_dir):
    calls = {"opened": []}

    def fake_serve(app, sock, on_started=None, on_stopping=()):
        calls["port"] = sock.getsockname()[1]
        calls["on_stopping"] = list(on_stopping)
        sessions = on_stopping[0].__self__
        calls["sessions"] = sessions
        calls["scope_dir"] = sessions._directory.path
        calls["scope_files"] = sorted(p.name for p in sessions._directory.path.iterdir())
        calls["scope_file"] = sessions._directory.new_file()
        calls["adapter"] = sessions._spawn(calls["scope_file"])
        calls["static_dir"] = app.app.routes[-1].app.directory
        calls["files"] = sorted(p.name for p in _runtime().iterdir())
        calls["opened_before_serving"] = list(calls["opened"])
        if on_started:
            on_started()
        hook = calls.get("during")
        if hook:
            hook()

    def chosen(root, requested=None):
        calls["harness"] = (root, requested)
        return CLAUDE

    monkeypatch.setattr(_server, "serve", fake_serve)
    monkeypatch.setattr(_launch, "open_browser", lambda page: calls["opened"].append(page))
    monkeypatch.setattr(webapp_build, "APP_DIR", app_dir)
    monkeypatch.setattr(harness, "resolve", chosen)
    return calls


def test_clean_run_prints_url_and_cleans_up(served, capsys):
    assert serve.serve(port=0, open_browser=False) == 0
    out = capsys.readouterr().out
    assert f"http://127.0.0.1:{served['port']}/#token=" in out
    assert {"open.html", "server.json"} <= set(served["files"])
    assert not (_runtime() / "open.html").exists()
    assert not (_runtime() / "server.json").exists()
    assert served["opened"] == []
    assert f"chitragupta webapp: http://127.0.0.1:{served['port']}/#token=" in out


def test_the_request_is_handed_on_and_the_chosen_agent_is_named(served, capsys):
    assert serve.serve(port=0, open_browser=False, agent="claude") == 0
    assert served["harness"] == (config.discover_project_root(), "claude")
    out = capsys.readouterr().out
    assert out.endswith("\nStop it with Ctrl-C.\nThank you for using Chitragupta, Bye for now\n")
    assert "#" not in out.split("#token=", 1)[1].split("\n", 1)[1]


@pytest.fixture
def agent_project(isolated_config, monkeypatch, app_dir, tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    empty = tmp_path / "empty-path"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    monkeypatch.setattr(config, "discover_project_root", lambda: root)
    monkeypatch.setattr(webapp_build, "APP_DIR", app_dir)
    monkeypatch.setattr(_server, "bind_socket", lambda port: pytest.fail("bound a socket"))
    return root


def test_a_running_server_is_named_before_any_agent_is_resolved(agent_project, monkeypatch, capsys):
    monkeypatch.setattr(harness, "resolve", lambda *a: pytest.fail("resolved an agent"))
    monkeypatch.setattr(codex_home, "prepare", lambda root: pytest.fail("prepared a home"))
    directory = _launch.runtime_dir(agent_project)
    _launch.write_server_file(directory, 8123, os.getpid())
    with pipeline_lock(directory / "server.lock"):
        assert serve.serve(port=0, open_browser=False) == serve.EXIT_REFUSED
    err = capsys.readouterr().err
    assert "already running on port 8123 for this project" in err
    assert "--agent" not in err


def test_a_server_file_left_by_a_stopped_server_does_not_refuse_early(
    agent_project, monkeypatch, capsys
):
    directory = _launch.runtime_dir(agent_project)
    _launch.write_server_file(directory, 8123, os.getpid())
    assert serve.serve(port=0, open_browser=False) == serve.EXIT_REFUSED
    assert "already running" not in capsys.readouterr().err


def test_claude_not_installed_refuses_clearly_before_binding(agent_project, capsys):
    assert serve.serve(port=0, open_browser=False, agent="claude") == serve.EXIT_REFUSED
    err = capsys.readouterr().err
    assert "Claude Code is not installed" in err and "PATH" in err
    assert not webapp_runtime.folder(agent_project).exists()


def test_several_agents_and_no_terminal_refuse_before_binding(agent_project, capsys):
    for config_file in (
        agent_project / ".claude" / "settings.json",
        agent_project / ".codex" / "hooks.json",
    ):
        config_file.parent.mkdir()
        config_file.write_text("{}", encoding="utf-8")
    assert serve.serve(port=0, open_browser=False) == serve.EXIT_REFUSED
    assert "--agent claude or --agent codex" in capsys.readouterr().err


def test_codex_not_installed_refuses_naming_its_install_command(agent_project, capsys):
    assert serve.serve(port=0, open_browser=False, agent="codex") == serve.EXIT_REFUSED
    err = capsys.readouterr().err
    assert "Codex is not installed" in err and "npm install -g @openai/codex" in err


def test_a_codex_config_that_does_not_parse_refuses_before_binding(
    agent_project, capsys, monkeypatch, tmp_path
):
    person = tmp_path / "person-codex"
    person.mkdir()
    (person / "config.toml").write_text("model = ", encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(person))
    monkeypatch.setattr(harness, "resolve", lambda root, requested=None: CODEX)
    assert serve.serve(port=0, open_browser=False) == serve.EXIT_REFUSED
    assert "could not read the Codex config" in capsys.readouterr().err
    assert not webapp_runtime.folder(agent_project).exists()


def test_codex_runs_in_the_webapps_own_home_and_settles_it_at_stop(served, monkeypatch, tmp_path):
    person = tmp_path / "person-codex"
    monkeypatch.setenv("CODEX_HOME", str(person))
    monkeypatch.setattr(harness, "resolve", lambda root, requested=None: CODEX)
    settled = []
    monkeypatch.setattr(codex_home, "settle", settled.append)
    assert serve.serve(port=0, open_browser=False) == 0
    root = config.discover_project_root()
    home = codex_home.home_path(root, person)
    adapter, sessions = served["adapter"], served["sessions"]
    assert isinstance(adapter, codex.CodexAdapter)
    assert adapter.command() == ["codex", "app-server"]
    assert (adapter._cwd, adapter._home) == (root, home)
    assert adapter._scope_file == served["scope_file"].path
    assert served["scope_files"] == []
    assert sessions._layout.codex_home == home
    assert (home / "config.toml").is_file()
    assert [found.path for found in settled] == [home]
    asyncio.run(sessions.stop_all())
    assert [found.path for found in settled] == [home, home]


def test_opencode_runs_in_the_webapps_own_home_and_settles_it_at_stop(served, monkeypatch):
    monkeypatch.setattr(harness, "resolve", lambda root, requested=None: OPENCODE)
    settled = []
    monkeypatch.setattr(opencode_home, "settle", settled.append)
    assert serve.serve(port=0, open_browser=False) == 0
    root = config.discover_project_root()
    home = opencode_home.home_path()
    adapter, sessions = served["adapter"], served["sessions"]
    assert isinstance(adapter, opencode.OpenCodeAdapter)
    assert (adapter._program, adapter._cwd) == (("opencode",), root)
    assert adapter._scope_file == served["scope_file"].path
    assert sessions._layout.opencode_home == home
    assert adapter._reader.layout == sessions._layout
    assert (home / "config" / "opencode" / "opencode.json").is_file()
    assert served["scope_files"] == []
    assert [found.path for found in settled] == [home]
    asyncio.run(sessions.stop_all())
    assert [found.path for found in settled] == [home, home]


def test_the_job_runner_stops_with_the_server_and_is_killed_after_it(served, monkeypatch):
    killed = []
    monkeypatch.setattr(_jobs.JobRunner, "kill_all", lambda self: killed.append(self))
    assert serve.serve(port=0, open_browser=False) == 0
    stop = served["on_stopping"][1]
    assert isinstance(stop.__self__, _jobs.JobRunner) and stop == stop.__self__.stop_all
    assert killed == [stop.__self__]


def test_a_server_that_ends_without_its_lifespan_still_closes_the_slow_lanes(served, monkeypatch):
    closed = []
    monkeypatch.setattr(_spare.Spares, "close", lambda self: closed.append(type(self)))
    monkeypatch.setattr(_searcher.Searcher, "close", lambda self: closed.append(type(self)))
    assert serve.serve(port=0, open_browser=False) == 0
    assert closed == [_spare.Spares, _searcher.Searcher]


def test_the_agent_sessions_stop_with_the_server_and_their_directory_goes(served, monkeypatch):
    killed = []

    def kill_all(self):
        killed.append(self)

    monkeypatch.setattr(sessions_module.Sessions, "kill_all", kill_all)
    assert serve.serve(port=0, open_browser=False) == 0
    sessions = served["sessions"]
    assert served["on_stopping"][0] == sessions.stop_all
    assert served["scope_files"] == ["claude-settings.json"]
    assert served["scope_dir"].name.startswith("chitragupta-webapp-")
    assert not served["scope_dir"].exists()
    assert killed == [sessions]
    assert sessions._layout.root == config.discover_project_root()
    assert sessions._layout.scope_dir == served["scope_dir"]


def test_a_spawned_adapter_runs_the_chosen_program_in_the_project(served):
    assert serve.serve(port=0, open_browser=False) == 0
    adapter, scope_file = served["adapter"], served["scope_file"]
    assert adapter.command()[0] == "claude"
    assert adapter._cwd == config.discover_project_root()
    assert adapter._scope_file == scope_file.path
    assert adapter._settings == served["scope_dir"] / "claude-settings.json"


def test_the_built_app_is_what_is_served(served, app_dir):
    assert serve.serve(port=0, open_browser=False) == 0
    assert served["static_dir"] == app_dir


def test_the_browser_is_opened_on_the_launch_file(served):
    assert serve.serve(port=0, open_browser=True) == 0
    assert served["opened"] == [_runtime() / "open.html"]


def test_the_browser_is_opened_only_once_the_server_is_serving(served):
    assert serve.serve(port=0, open_browser=True) == 0
    assert served["opened_before_serving"] == []


def test_the_requested_port_is_used(served):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    free = sock.getsockname()[1]
    sock.close()
    assert serve.serve(port=free, open_browser=False) == 0
    assert served["port"] == free


def test_port_taken_refuses(served, capsys):
    holder = socket.socket()
    holder.bind(("127.0.0.1", 0))
    holder.listen()
    port = holder.getsockname()[1]
    try:
        assert serve.serve(port=port, open_browser=False) == serve.EXIT_REFUSED
    finally:
        holder.close()
    assert str(port) in capsys.readouterr().err


def test_second_instance_refuses_with_the_port(served, capsys):
    directory = _runtime()
    _launch.write_server_file(directory, 8123, 1)
    with pipeline_lock(directory / "server.lock"):
        assert serve.serve(port=0, open_browser=False) == serve.EXIT_REFUSED
    assert "8123" in capsys.readouterr().err


def test_second_instance_while_the_first_is_starting(served, capsys):
    with pipeline_lock(_runtime() / "server.lock"):
        assert serve.serve(port=0, open_browser=False) == serve.EXIT_REFUSED
    assert "starting" in capsys.readouterr().err


def test_does_not_take_the_corpus_lock(served):
    def take_corpus_lock():
        with pipeline_lock():
            served["corpus_lock"] = True

    served["during"] = take_corpus_lock
    assert serve.serve(port=0, open_browser=False) == 0
    assert served["corpus_lock"] is True


def test_stale_runtime_files_are_overwritten(served):
    directory = _runtime()
    _launch.write_server_file(directory, 1, 1)
    _launch.write_open_file(directory, "http://127.0.0.1:1/#token=old")
    assert serve.serve(port=0, open_browser=False) == 0
    assert served["port"] != 1


def test_keyboard_interrupt_is_a_clean_stop(served):
    def interrupt():
        raise KeyboardInterrupt

    served["during"] = interrupt
    assert serve.serve(port=0, open_browser=False) == 0
    assert not (_runtime() / "server.json").exists()


def test_under_a_write_scope_it_refuses_before_it_binds(tmp_path, monkeypatch, capsys):
    path = tmp_path / "scope-0123456789abcdef"
    path.write_text("read\n", encoding="utf-8")
    monkeypatch.setenv(scope.VARIABLE, str(path))
    monkeypatch.setattr(serve, "_run", pytest.fail)
    assert serve.serve(port=0, open_browser=False) == 1
    assert "`webapp`" in capsys.readouterr().err


def test_an_interrupt_before_the_agent_starts_still_cleans_up(served, monkeypatch):
    def interrupted(directory, url):
        raise KeyboardInterrupt

    monkeypatch.setattr(_launch, "write_open_file", interrupted)
    assert serve.serve(port=0, open_browser=False) == 0
    assert "sessions" not in served
    assert not (_runtime() / "server.json").exists()


def test_every_runtime_file_is_outside_the_project_and_a_second_start_finds_the_server(
    served, capsys
):
    found = {}

    def during():
        directory = _runtime()
        page = directory / "open.html"
        token = page.read_text(encoding="utf-8").split("#token=")[1].split('"')[0]
        found["modes"] = {p.name: stat.S_IMODE(p.stat().st_mode) for p in directory.iterdir()}
        found["folder"] = stat.S_IMODE(directory.stat().st_mode)
        found["holders"] = [
            path
            for path in config.CONTENT_DIR.parent.rglob("*")
            if path.is_file() and token.encode() in path.read_bytes()
        ]
        found["second"] = serve.serve(port=0, open_browser=False)

    served["during"] = during
    assert serve.serve(port=0, open_browser=False) == 0
    assert found["holders"] == []
    assert found["second"] == serve.EXIT_REFUSED
    assert f"already running on port {served['port']}" in capsys.readouterr().err
    assert {"open.html", "server.json", "server.lock", "server.lock.holder"} <= set(found["modes"])
    assert not _runtime().is_relative_to(config.discover_project_root())
    assert not (_runtime() / "open.html").exists()
    if sys.platform != "win32":
        assert found["folder"] == 0o700
        assert set(found["modes"].values()) == {0o600}


def test_a_start_deletes_an_older_versions_runtime_files_and_folder_under_content(served):
    legacy = config.CONTENT_DIR / ".webapp"
    legacy.mkdir(parents=True)
    (legacy / "open.html").write_text("#token=old", encoding="utf-8")
    for name in ("server.json", "server.lock", "server.lock.holder"):
        (legacy / name).write_text("{}", encoding="utf-8")
    assert serve.serve(port=0, open_browser=False) == 0
    assert not legacy.exists()


def test_the_server_ends_core_thread_renders_when_it_stops(served, monkeypatch):
    stopped = []
    monkeypatch.setattr(serve.tex_engine, "stop_running", lambda: stopped.append(True))
    assert serve.serve(port=0, open_browser=False) == 0
    asyncio.run(served["on_stopping"][-1]())
    assert stopped == [True]


def test_a_starting_webapp_waits_out_a_probe_of_its_lock(served, monkeypatch):
    lock = _launch.private_lock(_runtime())
    probe = sqlite3.connect(lock, timeout=0, isolation_level=None)
    probe.execute("BEGIN IMMEDIATE")
    monkeypatch.setattr(runlock, "_pause", lambda: probe.execute("ROLLBACK"))
    try:
        assert serve.serve(port=0, open_browser=False) == 0
    finally:
        probe.close()


@pytest.mark.parametrize("interrupted", [False, True])
def test_a_stopped_server_says_goodbye(served, capsys, interrupted):
    def stop():
        if interrupted:
            raise KeyboardInterrupt

    served["during"] = stop
    assert serve.serve(port=0, open_browser=False) == 0
    out = capsys.readouterr().out
    assert out.endswith("\nThank you for using Chitragupta, Bye for now\n")
