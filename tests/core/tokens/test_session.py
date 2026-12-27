import json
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


def _codex_thread(home: Path, thread: str, parent: str | None, output: int = 5) -> Path:
    path = home / "sessions/2026/12/31" / f"rollout-2026-12-31T10-00-00-{thread}.jsonl"
    meta = {"id": thread, "session_id": "root", "parent_thread_id": parent}
    total = {"input_tokens": 100, "cached_input_tokens": 50, "output_tokens": output}
    rows = [
        {"type": "session_meta", "payload": meta},
        {"payload": {"type": "token_count", "info": {"total_token_usage": total}}},
    ]
    _touch(path).write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def test_a_codex_subagents_command_belongs_to_the_root_session(tmp_path):
    root = _codex_thread(tmp_path, "root", None)
    _codex_thread(tmp_path, "child", "root", 7)
    environ = {"CODEX_THREAD_ID": "child", "CODEX_HOME": str(tmp_path)}
    found = _session.current(environ, tmp_path)
    assert found == _session.Session("codex", "root", root, "child")
    got = _session.read(found)
    assert (got.agent, got.own["output"], got.usage["output"]) == ("child", 7, 12)


def test_a_codex_root_threads_command_names_no_subagent(tmp_path):
    root = _codex_thread(tmp_path, "root", None)
    environ = {"CODEX_THREAD_ID": "root", "CODEX_HOME": str(tmp_path)}
    assert _session.current(environ, tmp_path) == _session.Session("codex", "root", root)


def test_a_codex_subagent_whose_root_is_gone_is_its_own_session(tmp_path):
    child = _codex_thread(tmp_path, "child", "root")
    environ = {"CODEX_THREAD_ID": "child", "CODEX_HOME": str(tmp_path)}
    found = _session.current(environ, tmp_path)
    assert found == _session.Session("codex", "child", child)
    assert _session.read(found).subagents is False


@pytest.mark.parametrize("given", [True, False])
@pytest.mark.parametrize("session_id", ["child", "root"])
def test_named_maps_a_codex_child_transcript_to_its_root(tmp_path, given, session_id):
    root = _codex_thread(tmp_path / "home", "root", None)
    child = _codex_thread(tmp_path / "home", "child", "root")
    environ = {"CODEX_HOME": str(tmp_path / ("elsewhere" if given else "home"))}
    transcript = str(child) if given else None
    got = _session.named("codex", session_id, transcript, tmp_path, environ)
    thread = "child" if given or session_id == "child" else None
    assert got == _session.Session("codex", "root", root, thread)


def test_an_unreadable_codex_rollout_names_its_own_thread_and_fails_when_read(tmp_path):
    rollout = tmp_path / "sessions/2026/12/31/rollout-2026-12-31T10-00-00-thr1.jsonl"
    rollout.mkdir(parents=True)
    environ = {"CODEX_THREAD_ID": "thr1", "CODEX_HOME": str(tmp_path)}
    found = _session.current(environ, tmp_path)
    assert found == _session.Session("codex", "thr1", rollout)
    with pytest.raises(OSError):
        _session.read(found)


def _webapp_shell(tmp_path: Path, data: Path, scope_dir: str) -> dict:
    scope = _touch(tmp_path / scope_dir / "scope-0123456789abcdef")
    return {
        "OPENCODE": "1",
        "HOME": str(tmp_path),
        "XDG_DATA_HOME": str(data),
        "CHITRAGUPTA_WRITE_SCOPE_FILE": str(scope),
    }


def _two_databases(tmp_path: Path, root: Path) -> tuple[Path, Path, Path]:
    person = tmp_path / "xdg"
    webapp = person / "opencode" / "chitragupta-webapp" / "data"
    _opencode_db(person, [("ses_person", None, str(root), 2)])
    _opencode_db(webapp, [("ses_webapp", None, str(root), 1)])
    return person, webapp, webapp / "opencode" / "opencode.db"


def test_an_opencode_shell_in_the_webapp_reads_the_webapp_database(tmp_path):
    root = tmp_path / "proj"
    person, _, db = _two_databases(tmp_path, root)
    environ = _webapp_shell(tmp_path, person, "chitragupta-webapp-x")
    assert _session.current(environ, root) == _session.Session("opencode", "ses_webapp", db)
    assert _session.named("opencode", "ses_webapp", None, root, environ).log == db


def test_the_webapp_opencode_server_is_not_moved_twice(tmp_path):
    root = tmp_path / "proj"
    _, webapp, db = _two_databases(tmp_path, root)
    environ = _webapp_shell(tmp_path, webapp, "chitragupta-webapp-x")
    assert _session.current(environ, root) == _session.Session("opencode", "ses_webapp", db)
    assert _session.named("opencode", "ses_webapp", None, root, environ).log == db


def test_a_scope_variable_naming_no_webapp_scope_file_reads_the_persons_database(tmp_path):
    root = tmp_path / "proj"
    person, _, _ = _two_databases(tmp_path, root)
    environ = _webapp_shell(tmp_path, person, "elsewhere")
    assert _session.current(environ, root).id == "ses_person"
