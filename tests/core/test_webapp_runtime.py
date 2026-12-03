import hashlib
import os
from pathlib import Path

import pytest

from chitragupta.core import webapp_runtime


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
    assert [Path(f["path"]).parent for f in payload["files"]] == [folder] * 4
    assert list(payload) == [
        "verb",
        "command",
        "version",
        "project",
        "folder",
        "files",
        "notes",
    ]
