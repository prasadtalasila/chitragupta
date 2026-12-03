import json
import os
import stat
import sys
from pathlib import Path

import pytest

from chitragupta.core import webapp_runtime
from chitragupta.core.runlock import pipeline_lock
from chitragupta.webapp import _launch

POSIX_ONLY = pytest.mark.skipif(sys.platform == "win32", reason="file modes are no-ops on Windows")


def _mode(path):
    return stat.S_IMODE(path.stat().st_mode)


def test_token_shape():
    first, second = _launch.new_token(), _launch.new_token()
    assert first != second
    assert len(first) >= 43


def test_launch_url():
    assert _launch.launch_url(8123, "abc") == "http://127.0.0.1:8123/#token=abc"


def test_runtime_dir_is_the_projects_folder_in_the_state_home(isolated_config, tmp_path):
    root = isolated_config.CONTENT_DIR.parent
    directory = _launch.runtime_dir(root)
    assert directory == webapp_runtime.folder(root)
    assert directory.parent == Path(os.environ["XDG_STATE_HOME"]) / "chitragupta"
    assert directory.is_dir()
    assert not directory.is_relative_to(tmp_path)


@POSIX_ONLY
def test_the_lock_and_its_holder_are_created_private(isolated_config):
    directory = _launch.runtime_dir(isolated_config.CONTENT_DIR.parent)
    lock = _launch.private_lock(directory)
    assert lock == directory / "server.lock"
    with pipeline_lock(lock):
        modes = {path.name: _mode(path) for path in directory.iterdir()}
    assert {"server.lock", "server.lock.holder"} <= set(modes)
    assert set(modes.values()) == {0o600}


LEGACY = ("open.html", "server.json", "server.lock", "server.lock.holder")


def test_every_legacy_runtime_file_and_then_its_empty_folder_are_removed(isolated_config):
    legacy = isolated_config.CONTENT_DIR / ".webapp"
    legacy.mkdir(parents=True)
    for name in LEGACY:
        (legacy / name).write_text("x", encoding="utf-8")
    _launch.remove_legacy_files(isolated_config.CONTENT_DIR)
    _launch.remove_legacy_files(isolated_config.CONTENT_DIR)
    assert not legacy.exists()
    assert isolated_config.CONTENT_DIR.is_dir()


def test_a_legacy_folder_holding_anything_else_is_kept_with_it(isolated_config):
    legacy = isolated_config.CONTENT_DIR / ".webapp"
    (legacy / "server.json").mkdir(parents=True)
    (legacy / "notes.txt").write_text("mine", encoding="utf-8")
    (legacy / "open.html").write_text("x", encoding="utf-8")
    _launch.remove_legacy_files(isolated_config.CONTENT_DIR)
    assert sorted(path.name for path in legacy.iterdir()) == ["notes.txt", "server.json"]


@POSIX_ONLY
def test_a_legacy_name_that_is_a_symlink_is_left_and_its_target_kept(isolated_config, tmp_path):
    target = tmp_path / "elsewhere.txt"
    target.write_text("keep", encoding="utf-8")
    legacy = isolated_config.CONTENT_DIR / ".webapp"
    legacy.mkdir(parents=True)
    (legacy / "server.json").symlink_to(target)
    _launch.remove_legacy_files(isolated_config.CONTENT_DIR)
    assert (legacy / "server.json").is_symlink()
    assert target.read_text(encoding="utf-8") == "keep"


@POSIX_ONLY
def test_a_legacy_folder_that_is_a_symlink_is_never_followed(isolated_config, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    for name in LEGACY:
        (elsewhere / name).write_text("keep", encoding="utf-8")
    isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    (isolated_config.CONTENT_DIR / ".webapp").symlink_to(elsewhere, target_is_directory=True)
    _launch.remove_legacy_files(isolated_config.CONTENT_DIR)
    assert sorted(path.name for path in elsewhere.iterdir()) == sorted(LEGACY)
    assert (isolated_config.CONTENT_DIR / ".webapp").is_symlink()


def test_no_legacy_folder_is_nothing_to_remove(isolated_config):
    _launch.remove_legacy_files(isolated_config.CONTENT_DIR)
    assert not (isolated_config.CONTENT_DIR / ".webapp").exists()


@POSIX_ONLY
def test_runtime_dir_is_private(isolated_config):
    assert _mode(_launch.runtime_dir(isolated_config.CONTENT_DIR.parent)) == 0o700


def test_open_file_redirects(isolated_config):
    url = _launch.launch_url(8123, "abc")
    page = _launch.write_open_file(_launch.runtime_dir(isolated_config.CONTENT_DIR.parent), url)
    text = page.read_text(encoding="utf-8")
    assert f'<meta http-equiv="refresh" content="0;url={url}">' in text
    assert f'<a href="{url}">' in text


@POSIX_ONLY
def test_open_file_is_private(isolated_config):
    page = _launch.write_open_file(
        _launch.runtime_dir(isolated_config.CONTENT_DIR.parent), "http://127.0.0.1:1/#token=x"
    )
    assert _mode(page) == 0o600


def test_server_file_has_no_token(isolated_config):
    directory = _launch.runtime_dir(isolated_config.CONTENT_DIR.parent)
    path = _launch.write_server_file(directory, 8123, 42)
    assert json.loads(path.read_text(encoding="utf-8")) == {"port": 8123, "pid": 42}
    assert _launch.read_server_port(directory) == 8123


@POSIX_ONLY
def test_server_file_is_private(isolated_config):
    assert (
        _mode(
            _launch.write_server_file(_launch.runtime_dir(isolated_config.CONTENT_DIR.parent), 1, 1)
        )
        == 0o600
    )


@pytest.mark.parametrize("content", [None, "not json", '{"pid": 1}', '{"port": "x"}', "[]"])
def test_read_server_port_tolerates_a_bad_file(isolated_config, content):
    directory = _launch.runtime_dir(isolated_config.CONTENT_DIR.parent)
    if content is not None:
        (directory / _launch.SERVER_FILE).write_text(content, encoding="utf-8")
    assert _launch.read_server_port(directory) is None


def test_overwrites_a_leftover_file(isolated_config):
    directory = _launch.runtime_dir(isolated_config.CONTENT_DIR.parent)
    _launch.write_server_file(directory, 1, 1)
    _launch.write_server_file(directory, 2, 2)
    assert _launch.read_server_port(directory) == 2


def test_browser_gets_a_file_uri_not_the_token(isolated_config):
    seen = []
    page = _launch.write_open_file(
        _launch.runtime_dir(isolated_config.CONTENT_DIR.parent), "http://127.0.0.1:1/#token=secret"
    )
    assert _launch.open_browser(page, opener=lambda uri: seen.append(uri) or True) is True
    assert seen == [page.as_uri()]
    assert "secret" not in seen[0]


def test_remove_is_idempotent(isolated_config):
    directory = _launch.runtime_dir(isolated_config.CONTENT_DIR.parent)
    _launch.write_open_file(directory, "http://127.0.0.1:1/#token=x")
    _launch.write_server_file(directory, 1, 1)
    _launch.remove_runtime_files(directory)
    _launch.remove_runtime_files(directory)
    assert not (directory / _launch.OPEN_FILE).exists()
    assert not (directory / _launch.SERVER_FILE).exists()


def test_a_failed_write_leaves_no_temp_file(isolated_config, monkeypatch):
    directory = _launch.runtime_dir(isolated_config.CONTENT_DIR.parent)

    def refuse(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(_launch.os, "replace", refuse)
    with pytest.raises(OSError):
        _launch.write_server_file(directory, 1, 1)
    assert list(directory.iterdir()) == []


def test_every_user_facing_string_says_webapp(isolated_config):
    page = _launch.write_open_file(
        _launch.runtime_dir(isolated_config.CONTENT_DIR.parent), "http://127.0.0.1:1/#token=x"
    )
    text = page.read_text(encoding="utf-8")
    assert "Open the chitragupta webapp" in text
    assert "workbench" not in text
    assert "webapp" in text
