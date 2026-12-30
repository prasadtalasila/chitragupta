import builtins
import socket
import types

import pytest

from chitragupta.core import config, settings, webapp_build
from chitragupta.webapp import _app, _launch, _server, serve
from chitragupta.webapp.agent import harness, scope_files
from chitragupta.webapp.agent import sessions as sessions_module
from chitragupta.webapp.setup import app as setup_app
from chitragupta.webapp.setup import serve as setup_serve

SHARED = [
    "bind_socket",
    "new_token",
    "catch_stop_signals",
    "write_server_file",
    "write_open_file",
]
SERVERS = {
    "main": [*SHARED, "ScopeDirectory", "print", "Sessions", "build_app", "serve"],
    "setup": [*SHARED, "build_setup_app", "print", "serve"],
}
CASES = [(server, step) for server, steps in SERVERS.items() for step in steps]
UNCAUGHT = SHARED[:3]  # Windows runs this file too: its signals and open files differ


def ending(server, failed_at=None):
    steps = SERVERS[server]
    reached = steps if failed_at is None else steps[: steps.index(failed_at)]
    if "catch_stop_signals" not in reached:
        return []
    scopes = ["scopes.remove"] if "ScopeDirectory" in reached else []
    return ["restore_signals", "sock.close", *scopes, "remove_runtime_files"]


def up_to(server, step):
    steps = SERVERS[server]
    return [*steps[: steps.index(step) + 1], *ending(server, step)]


class Run:
    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.seen = []
        self.failing = {}

    def note(self, owner, name, stand_in=None):
        real = stand_in or getattr(owner, name)

        def step(*args, **kwargs):
            self.seen.append(name)
            if name in self.failing:
                raise self.failing[name]
            return real(*args, **kwargs)

        self.monkeypatch.setattr(owner, name, step)

    def note_end(self, kind, name, said):
        real = getattr(kind, name)

        def step(one):
            self.seen.append(said)
            real(one)

        return type(kind.__name__, (kind,), {name: step})

    def __call__(self, server, failed_at=None, error=None):
        if failed_at is not None:
            self.failing[failed_at] = error
        if server == "main":
            return serve.serve(port=0, open_browser=False)
        return setup_serve.serve(port=0, open_browser=False, reconfigure=False)


@pytest.fixture(name="project")
def fixture_project(tmp_path, monkeypatch, app_dir):
    for one in settings.SETTINGS:
        monkeypatch.delenv(one.env, raising=False)
    monkeypatch.delenv("CONFIG_PATH", raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    root = tmp_path / "project"
    root.mkdir()
    (root / "config.toml").write_text("", encoding="utf-8")
    (app_dir / "setup.html").write_text("x", encoding="utf-8")
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(root))
    monkeypatch.setattr(webapp_build, "APP_DIR", app_dir)
    monkeypatch.setattr(config, "discover_project_root", lambda: root)
    claude = harness.Harness("claude", "Claude Code", ("claude",))
    monkeypatch.setattr(harness, "resolve", lambda *_: claude)


@pytest.fixture(name="run")
def fixture_run(project, monkeypatch):
    run = Run(monkeypatch)
    monkeypatch.setattr(socket, "socket", run.note_end(socket.socket, "close", "sock.close"))
    scopes = run.note_end(scope_files.ScopeDirectory, "remove", "scopes.remove")
    run.note(scope_files, "ScopeDirectory", scopes)
    for name in ("bind_socket", "catch_stop_signals", "restore_signals"):
        run.note(_server, name)
    for name in ("new_token", "write_server_file", "write_open_file", "remove_runtime_files"):
        run.note(_launch, name)
    run.note(sessions_module, "Sessions")
    run.note(_app, "build_app")
    run.note(setup_app, "build_setup_app", lambda **_: types.SimpleNamespace())
    run.note(_server, "serve", lambda *_, **__: None)
    run.note(builtins, "print")
    return run


@pytest.mark.parametrize("server", SERVERS)
def test_a_server_starts_and_ends_in_this_order(run, server):
    goodbye = ["print"] if server == "main" else []
    assert run(server) == 0
    assert run.seen == [*SERVERS[server], *ending(server), *goodbye]


@pytest.mark.parametrize("server, step", CASES)
def test_a_step_that_fails_is_cleaned_up_after_and_its_error_is_raised(run, server, step):
    with pytest.raises(OSError, match="odd"):
        run(server, step, OSError("odd"))
    assert run.seen == up_to(server, step)


@pytest.mark.parametrize("server, step", [case for case in CASES if case[1] in UNCAUGHT])
def test_an_interrupt_before_the_signals_are_caught_is_raised(run, server, step):
    with pytest.raises(KeyboardInterrupt):
        run(server, step, KeyboardInterrupt())
    assert run.seen == up_to(server, step)


@pytest.mark.parametrize(
    "server, step", [case for case in CASES if case[1] not in UNCAUGHT and case[1] != "print"]
)
def test_an_interrupt_after_the_signals_are_caught_is_a_clean_stop(run, server, step):
    goodbye = ["print"] if server == "main" else []
    assert run(server, step, KeyboardInterrupt()) == 0
    assert run.seen == [*up_to(server, step), *goodbye]


@pytest.mark.parametrize("server", SERVERS)
def test_a_port_it_cannot_take_starts_nothing(run, server, capsys):
    taken = _server.PortUnavailable(98, "port 1 is not available")
    assert run(server, "bind_socket", taken) == 2
    said = "port 1 is not available; choose another --port, or leave it out\n"
    assert capsys.readouterr().err.endswith(said)
    assert run.seen == ["bind_socket", "print"]
