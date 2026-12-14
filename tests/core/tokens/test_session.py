import os
import sqlite3
from pathlib import Path

import pytest

from chitragupta.core.tokens import _session


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("")
    return path


def test_codex_inside_claude_is_codex(tmp_path):
    rollout = _touch(
        tmp_path / "codex" / "sessions" / "2026" / "12" / "11" / "rollout-2026-t-thr1.jsonl"
    )
    _touch(tmp_path / "claude" / "projects" / "-x" / "cc1.jsonl")
    environ = {
        "CLAUDE_CODE_SESSION_ID": "cc1",
        "CLAUDE_CONFIG_DIR": str(tmp_path / "claude"),
        "CODEX_THREAD_ID": "thr1",
        "CODEX_HOME": str(tmp_path / "codex"),
    }
    got = _session.current(environ, tmp_path)
    assert got == _session.Session("codex", "thr1", rollout)


def test_claude_found_under_config_dir(tmp_path):
    log = _touch(tmp_path / "projects" / "-x" / "cc1.jsonl")
    environ = {"CLAUDE_CODE_SESSION_ID": "cc1", "CLAUDE_CONFIG_DIR": str(tmp_path)}
    assert _session.current(environ, tmp_path) == _session.Session("claude-code", "cc1", log)


def test_claude_home_comes_from_environ(tmp_path):
    log = _touch(tmp_path / ".claude" / "projects" / "-x" / "cc1.jsonl")
    environ = {"CLAUDE_CODE_SESSION_ID": "cc1", "HOME": str(tmp_path)}
    assert _session.current(environ, tmp_path).log == log


def _opencode_db(data: Path, rows: list[tuple]) -> Path:
    db = data / "opencode" / "opencode.db"
    db.parent.mkdir(parents=True)
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE session (id TEXT, parent_id TEXT, directory TEXT, time_updated INTEGER)"
    )
    con.executemany("INSERT INTO session VALUES (?,?,?,?)", rows)
    con.commit()
    con.close()
    return db


def test_opencode_picks_newest_root_session_in_root(tmp_path):
    root = tmp_path / "proj"
    db = _opencode_db(
        tmp_path / "data",
        [
            ("old-root", None, str(root), 1),
            ("new-elsewhere", None, "/elsewhere", 5),
            ("newest-child", "old-root", str(root), 9),
        ],
    )
    environ = {"OPENCODE": "1", "XDG_DATA_HOME": str(tmp_path / "data")}
    assert _session.current(environ, root) == _session.Session("opencode", "old-root", db)


def test_opencode_without_session_in_root_is_none(tmp_path):
    _opencode_db(tmp_path / "data", [("a", None, "/elsewhere", 1)])
    environ = {"OPENCODE": "1", "XDG_DATA_HOME": str(tmp_path / "data")}
    assert _session.current(environ, tmp_path / "proj") is None


def test_no_harness_env_is_none(tmp_path):
    assert _session.current({}, tmp_path) is None


def test_missing_log_is_lost(tmp_path):
    environ = {"CLAUDE_CODE_SESSION_ID": "cc1", "CLAUDE_CONFIG_DIR": str(tmp_path)}
    assert _session.current(environ, tmp_path) == _session.Lost("claude-code", "cc1")


def test_missing_codex_rollout_is_lost(tmp_path):
    environ = {"CODEX_THREAD_ID": "thr1", "CODEX_HOME": str(tmp_path)}
    assert _session.current(environ, tmp_path) == _session.Lost("codex", "thr1")


def test_named_prefers_given_transcript(tmp_path):
    log = _touch(tmp_path / "elsewhere.jsonl")
    got = _session.named("codex", "thr1", str(log), tmp_path, os.environ)
    assert got == _session.Session("codex", "thr1", log)


def test_named_opencode_unknown_id_is_none(tmp_path, monkeypatch):
    _opencode_db(tmp_path / "data", [("a", None, "/x", 1)])
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert _session.named("opencode", "nope", None, tmp_path, os.environ) is None
    assert _session.named("opencode", "a", None, tmp_path, os.environ).id == "a"


def test_named_opencode_child_session_is_none(tmp_path, monkeypatch):
    _opencode_db(tmp_path / "data", [("root", None, "/x", 1), ("child", "root", "/x", 2)])
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert _session.named("opencode", "child", None, tmp_path, os.environ) is None
    assert _session.named("opencode", "root", None, tmp_path, os.environ).id == "root"


def test_named_unknown_harness_is_none(tmp_path):
    assert _session.named("cursor", "s1", None, tmp_path, os.environ) is None


def test_named_codex_finds_its_rollout(tmp_path, monkeypatch):
    rollout = _touch(tmp_path / "codex" / "sessions" / "2026" / "rollout-2026-t-thr1.jsonl")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    got = _session.named("codex", "thr1", str(tmp_path / "gone.jsonl"), tmp_path, os.environ)
    assert got == _session.Session("codex", "thr1", rollout)


def test_named_claude_finds_its_transcript(tmp_path, monkeypatch):
    log = _touch(tmp_path / "claude" / "projects" / "-x" / "cc1.jsonl")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    assert _session.named("claude-code", "cc1", None, tmp_path, os.environ).log == log
    assert _session.named("claude-code", "cc2", None, tmp_path, os.environ) is None


def test_named_opencode_without_a_database_is_none(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert _session.named("opencode", "a", None, tmp_path, os.environ) is None


def test_named_opencode_with_a_broken_database_is_none(tmp_path, monkeypatch):
    _touch(tmp_path / "data" / "opencode" / "opencode.db").write_text("not a database")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert _session.named("opencode", "a", None, tmp_path, os.environ) is None


def test_read_dispatches_codex_and_opencode(tmp_path):
    rollout = _touch(tmp_path / "rollout-a-thr1.jsonl")
    assert _session.read(_session.Session("codex", "thr1", rollout)).usage["output"] == 0
    with pytest.raises(FileNotFoundError):
        _session.read(_session.Session("opencode", "a", tmp_path / "none.db"))


def test_named_finds_a_codex_rollout_under_the_given_codex_home(tmp_path, monkeypatch):
    rollout = _touch(tmp_path / "webapp-home" / "sessions" / "2026" / "rollout-2026-t-thr1.jsonl")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "person"))
    environ = {"CODEX_HOME": str(tmp_path / "webapp-home")}
    got = _session.named("codex", "thr1", None, tmp_path, environ)
    assert got == _session.Session("codex", "thr1", rollout)
