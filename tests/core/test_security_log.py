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
    reader = os.open(log, os.O_RDONLY | os.O_NONBLOCK)
    try:
        security_log.write(root, {"event": "ran", "id": "b"}, env)
        assert os.read(reader, 1) == b""
    finally:
        os.close(reader)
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


def test_doctor_names_the_log_before_anything_is_logged(root, env, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", env["XDG_STATE_HOME"])
    line = security_log.doctor_line(root)
    assert line.startswith("[ok] no approval decision logged yet")
    assert str(security_log.path(root)) in line


def test_doctor_reports_hook_failures_with_the_last_error(root, env, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", env["XDG_STATE_HOME"])
    security_log.write(root, {"event": "decision", "id": "a"})
    security_log.write(root, {"event": "hook_failed", "error": "ImportError"})
    security_log.write(root, {"event": "hook_failed", "error": "TimeoutError"})
    line = security_log.doctor_line(root)
    assert line.startswith(
        "[policy] the terminal policy hook failed 2 time(s), last with TimeoutError"
    )


def test_doctor_says_ok_when_the_log_holds_no_failure(root, env, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", env["XDG_STATE_HOME"])
    security_log.write(root, {"event": "decision", "id": "a"})
    assert security_log.doctor_line(root).startswith("[ok] approval decisions are logged to ")


def test_doctor_says_when_the_log_cannot_be_read(root, env, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", env["XDG_STATE_HOME"])
    security_log.path(root).mkdir(parents=True)
    assert security_log.doctor_line(root).startswith("[policy] the security log ")


def test_doctor_counts_a_failure_line_it_cannot_parse(root, env, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", env["XDG_STATE_HOME"])
    log = security_log.path(root)
    log.parent.mkdir(parents=True)
    log.write_text('{"event": "hook_failed", torn\n', encoding="utf-8")
    assert "failed 1 time(s), last with ?" in security_log.doctor_line(root)


def test_a_lone_surrogate_is_logged_escaped(root, env):
    security_log.write(root, {"event": "decision", "id": "a", "call": {"line": "echo \ud800"}}, env)
    raw = security_log.path(root, env).read_bytes()
    assert b"\\ud800" in raw
    (event,) = _events(root, env)
    assert (event["id"], event["call"]["line"]) == ("a", "echo \ud800")
    assert "unlogged" not in event


class _Unprintable:
    def __str__(self):
        raise RuntimeError("no text")


@pytest.mark.parametrize(
    "extra",
    [{"call": _Unprintable()}, {("a", "b"): 1}, {"id": _Unprintable()}],
    ids=["value", "key", "id"],
)
def test_an_event_that_cannot_be_serialised_still_leaves_a_marked_line(root, env, extra):
    security_log.write(root, {"event": "decision", "id": "a", **extra}, env)
    (event,) = _events(root, env)
    assert event["event"] == "decision" and event["v"] == 1
    assert event["unlogged"] in ("RuntimeError", "TypeError")
    assert event["id"] in ("a", None)


def test_a_self_referring_event_still_leaves_a_marked_line(root, env):
    event: dict = {"event": "answer", "id": "b"}
    event["self"] = event
    security_log.write(root, event, env)
    (found,) = _events(root, env)
    assert (found["event"], found["id"], found["unlogged"]) == ("answer", "b", "ValueError")


def test_a_log_path_that_cannot_be_made_raises_nothing(root, monkeypatch):
    def broken(*_args):
        raise ValueError("embedded null byte")

    monkeypatch.setattr(security_log, "path", broken)
    security_log.write(root, {"event": "ran", "id": "a"})
