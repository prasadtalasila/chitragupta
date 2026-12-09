import json
import os
import stat
import sys

import pytest

from chitragupta.core import security_log, webapp_runtime
from chitragupta.core.policy.actions import Command, ReadFile, WriteFile


@pytest.fixture
def env(tmp_path):
    return {"XDG_STATE_HOME": str(tmp_path / "state")}


@pytest.fixture
def root(tmp_path):
    found = tmp_path / "project"
    found.mkdir()
    return found


def _events(root, env):
    text = security_log.path(root, env).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def test_the_log_lives_beside_open_html(root, env):
    log = security_log.path(root, env)
    assert log.parent == webapp_runtime.folder(root, env)
    assert log.name == "security.jsonl"
    assert "security.jsonl" in webapp_runtime.FILES


def test_each_event_is_one_json_line_with_its_version_and_time(root, env):
    security_log.write(root, {"event": "ran", "id": "a"}, env)
    security_log.write(root, {"event": "ran", "id": "b"}, env)
    events = _events(root, env)
    assert [(e["v"], e["event"], e["id"]) for e in events] == [(1, "ran", "a"), (1, "ran", "b")]
    assert events[0]["ts"].endswith("Z") and "T" in events[0]["ts"]


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX modes")
def test_the_folder_and_the_file_are_private(root, env):
    security_log.write(root, {"event": "ran", "id": "a"}, env)
    log = security_log.path(root, env)
    assert stat.S_IMODE(log.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(log.stat().st_mode) == 0o600


def test_a_long_line_is_cut_and_marked(root):
    found = security_log.call([Command("x" * 5000)], "Bash")
    assert found == {"tool": "Bash", "line": "x" * 4096, "truncated": True}


def test_a_file_call_names_its_path_and_several_name_their_paths():
    one = security_log.call([ReadFile("content/a.md")], "Read")
    several = security_log.call([WriteFile("a"), WriteFile("b")], "apply_patch")
    assert one == {"tool": "Read", "path": "content/a.md", "truncated": False}
    assert several == {"tool": "apply_patch", "paths": ["a", "b"], "truncated": False}


def test_a_full_log_is_rotated_keeping_one(root, env, monkeypatch):
    monkeypatch.setattr(security_log, "ROTATE_AT", 10)
    security_log.write(root, {"event": "ran", "id": "old"}, env)
    security_log.write(root, {"event": "ran", "id": "new"}, env)
    rotated = security_log.path(root, env).with_name("security.1.jsonl")
    assert json.loads(rotated.read_text(encoding="utf-8"))["id"] == "old"
    assert [e["id"] for e in _events(root, env)] == ["new"]


def test_a_log_that_cannot_be_written_raises_nothing(root, env, monkeypatch):
    def refused(*args, **kwargs):
        raise PermissionError("read-only")

    monkeypatch.setattr(os, "open", refused)
    security_log.write(root, {"event": "ran", "id": "a"}, env)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX FIFOs and links")
def test_a_fifo_in_the_logs_place_is_never_waited_on(root, env):
    log = security_log.path(root, env)
    log.parent.mkdir(parents=True)
    os.mkfifo(log)
    security_log.write(root, {"event": "ran", "id": "a"}, env)
    assert stat.S_ISFIFO(log.stat().st_mode)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX links")
def test_a_link_in_the_logs_place_is_not_followed(root, env, tmp_path):
    target = tmp_path / "elsewhere.txt"
    target.write_text("", encoding="utf-8")
    log = security_log.path(root, env)
    log.parent.mkdir(parents=True)
    log.symlink_to(target)
    security_log.write(root, {"event": "ran", "id": "a"}, env)
    assert target.read_text(encoding="utf-8") == ""
