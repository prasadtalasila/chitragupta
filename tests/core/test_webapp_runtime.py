import hashlib
import json
import os
from pathlib import Path

import pytest

from chitragupta.core import runlock, webapp_runtime


@pytest.fixture
def home(tmp_path, monkeypatch):
    person = tmp_path / "person"
    person.mkdir()
    monkeypatch.setenv("HOME", str(person))
    monkeypatch.setenv("USERPROFILE", str(person))
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    return person


def test_an_absolute_xdg_state_home_is_used(home, tmp_path):
    state = tmp_path / "state"
    found = webapp_runtime.state_root({"XDG_STATE_HOME": str(state)})
    assert found == state / "chitragupta"


@pytest.mark.parametrize("named", ["", "relative/state"])
def test_without_an_absolute_xdg_state_home_it_is_under_the_home(home, named):
    found = webapp_runtime.state_root({"XDG_STATE_HOME": named}, platform="linux")
    assert found == home / ".local" / "state" / "chitragupta"


def test_the_environment_is_read_when_none_is_given(home, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "s"))
    assert webapp_runtime.state_root() == tmp_path / "s" / "chitragupta"


def test_windows_uses_local_app_data(home, tmp_path):
    local = tmp_path / "Local"
    found = webapp_runtime.state_root({"LOCALAPPDATA": str(local)}, platform="win32")
    assert found == local / "chitragupta"


def test_windows_without_local_app_data_uses_the_profile(home):
    found = webapp_runtime.state_root({}, platform="win32")
    assert found == home / "AppData" / "Local" / "chitragupta"


def test_the_hash_is_of_the_resolved_root_and_stable(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    expected = hashlib.sha256(os.path.normcase(str(root.resolve())).encode()).hexdigest()[:16]
    assert webapp_runtime.project_hash(root) == expected
    assert webapp_runtime.project_hash(root / "sub" / "..") == expected
    assert webapp_runtime.project_hash(tmp_path / "other") != expected


def test_the_folder_is_the_hash_in_the_state_root(tmp_path):
    root = tmp_path / "project"
    environ = {"XDG_STATE_HOME": str(tmp_path / "state")}
    found = webapp_runtime.folder(root, environ)
    assert found == tmp_path / "state" / "chitragupta" / webapp_runtime.project_hash(root)
    assert not found.is_relative_to(root)


def test_the_payload_names_every_file_in_the_folder(tmp_path):
    root = tmp_path / "project"
    payload = webapp_runtime.paths(root)
    folder = Path(payload["folder"])
    assert folder == webapp_runtime.folder(root)
    assert [Path(f["path"]).parent for f in payload["files"]] == [folder] * 5
    assert list(payload) == [
        "verb",
        "command",
        "version",
        "project",
        "folder",
        "files",
        "running",
        "port",
        "url",
        "notes",
    ]


def _server(folder, port=8123, pid=None):
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"port": port, "pid": os.getpid() if pid is None else pid})
    (folder / webapp_runtime.SERVER_FILE).write_text(text, encoding="utf-8")


def test_a_server_whose_lock_is_held_and_pid_alive_is_running_with_its_url(tmp_path):
    root = tmp_path / "project"
    folder = webapp_runtime.folder(root)
    _server(folder)
    with runlock.pipeline_lock(folder / webapp_runtime.LOCK_FILE):
        payload = webapp_runtime.paths(root)
    assert payload["running"] is True
    assert payload["port"] == 8123
    assert payload["url"] == "http://127.0.0.1:8123/"
    assert "token" not in json.dumps(payload)


def test_with_no_server_file_nothing_runs_and_the_lock_is_not_made(tmp_path):
    root = tmp_path / "project"
    payload = webapp_runtime.paths(root)
    assert (payload["running"], payload["port"], payload["url"]) == (False, None, None)
    assert not (webapp_runtime.folder(root) / webapp_runtime.LOCK_FILE).exists()


def test_a_server_file_left_behind_with_a_free_lock_is_not_running(tmp_path):
    root = tmp_path / "project"
    folder = webapp_runtime.folder(root)
    _server(folder)
    with runlock.pipeline_lock(folder / webapp_runtime.LOCK_FILE):
        pass
    assert webapp_runtime.paths(root)["running"] is False


def test_a_dead_pid_is_not_running_though_the_lock_is_held(tmp_path, monkeypatch):
    root = tmp_path / "project"
    folder = webapp_runtime.folder(root)
    _server(folder, pid=424242)
    monkeypatch.setattr(webapp_runtime, "alive", lambda pid: False)
    with runlock.pipeline_lock(folder / webapp_runtime.LOCK_FILE):
        assert webapp_runtime.paths(root)["running"] is False


@pytest.mark.parametrize(
    "text",
    ["{", "[]", '{"port": "1", "pid": 2}', '{"port": 1, "pid": "2"}', '{"port": true, "pid": 2}'],
)
def test_an_unreadable_server_file_is_no_server(tmp_path, text):
    (tmp_path / webapp_runtime.SERVER_FILE).write_text(text, encoding="utf-8")
    assert webapp_runtime.read_server(tmp_path) is None


def test_a_missing_server_file_is_no_server(tmp_path):
    assert webapp_runtime.read_server(tmp_path) is None


def test_this_process_is_alive_and_a_gone_one_is_not(monkeypatch):
    assert webapp_runtime.alive(os.getpid(), platform="linux") is True

    def gone(_pid, _signal):
        raise ProcessLookupError

    monkeypatch.setattr(webapp_runtime.os, "kill", gone)
    assert webapp_runtime.alive(424242, platform="linux") is False


def test_a_pid_owned_by_another_user_is_alive(monkeypatch):
    def denied(_pid, _signal):
        raise PermissionError

    monkeypatch.setattr(webapp_runtime.os, "kill", denied)
    assert webapp_runtime.alive(1, platform="linux") is True


def test_windows_never_signals_the_pid_and_leaves_it_to_the_lock(monkeypatch):
    def signalled(_pid, _signal):
        raise AssertionError("os.kill would end the process on Windows")

    monkeypatch.setattr(webapp_runtime.os, "kill", signalled)
    assert webapp_runtime.alive(1, platform="win32") is True
