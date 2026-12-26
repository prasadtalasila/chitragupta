import json
import multiprocessing
import os
import sys
import types

import pytest

from chitragupta.core import config, tokens
from chitragupta.core.tokens import _log


def test_append_adds_version_and_time(tmp_path):
    target = tmp_path / "sub" / "tokens.jsonl"
    _log.append({"kind": "mark"}, target)
    row = json.loads(target.read_text())
    assert row["v"] == 1
    assert row["kind"] == "mark"
    assert row["ts"].endswith("Z") and len(row["ts"]) == 20


def _writer(target, tag):
    for number in range(200):
        _log.append({"tag": tag, "n": number, "pad": "x" * 400}, target)


def test_parallel_appends_never_interleave(tmp_path):
    target = tmp_path / "tokens.jsonl"
    spawn = multiprocessing.get_context("spawn")
    procs = [spawn.Process(target=_writer, args=(target, i)) for i in range(8)]
    for proc in procs:
        proc.start()
    for proc in procs:
        proc.join()
    lines = target.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1600
    assert all(json.loads(line)["pad"] == "x" * 400 for line in lines)


def test_path_reads_content_dir_at_call_time(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path)
    assert _log.path() == tmp_path / "tokens.jsonl"


def test_checkpoint_swallows_unwritable_content(tmp_path, monkeypatch, capsys):
    transcript = tmp_path / "t.jsonl"
    transcript.write_text("")
    content = tmp_path / "content"
    (content / "tokens.jsonl").mkdir(parents=True)
    monkeypatch.setattr(config, "CONTENT_DIR", content)
    assert tokens.checkpoint("claude-code", "abc", str(transcript), tmp_path) is None
    assert not any((content / "tokens.jsonl").iterdir())
    assert capsys.readouterr() == ("", "")


def test_checkpoint_writes_a_line(tmp_path, monkeypatch):
    transcript = tmp_path / "t.jsonl"
    transcript.write_text("")
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    tokens.checkpoint("claude-code", "abc", str(transcript), tmp_path)
    row = json.loads((tmp_path / "content" / "tokens.jsonl").read_text())
    assert (row["kind"], row["session"], row["draft"], row["skill"]) == (
        "checkpoint",
        "abc",
        None,
        None,
    )
    assert row["usage"]["output"] == 0


def test_checkpoint_for_an_unknown_harness_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    assert tokens.checkpoint("cursor", "abc", None, tmp_path) is None
    assert not (tmp_path / "content" / "tokens.jsonl").exists()


class FakeMsvcrt(types.ModuleType):
    LK_UNLCK = 0
    LK_NBLCK = 2

    def __init__(self, failures=0, error=None):
        super().__init__("msvcrt")
        self.calls = []
        self.failures = failures
        self.error = error

    def locking(self, fd, mode, nbytes):
        self.calls.append((mode, os.lseek(fd, 0, os.SEEK_CUR), os.fstat(fd).st_size, nbytes))
        if mode == self.LK_NBLCK and self.error is not None:
            raise self.error
        if mode == self.LK_NBLCK and self.failures:
            self.failures -= 1
            raise PermissionError("locked")


@pytest.fixture
def windows(install_msvcrt):
    return lambda **kwargs: install_msvcrt(FakeMsvcrt(**kwargs))


def test_windows_locks_writes_the_whole_line_then_unlocks(tmp_path, windows):
    fake = windows()
    target = tmp_path / "tokens.jsonl"
    _log.append({"kind": "mark"}, target)
    size = len(target.read_bytes())
    assert target.read_bytes().endswith(b"}\n") and target.read_bytes().count(b"\n") == 1
    assert fake.calls == [
        (FakeMsvcrt.LK_NBLCK, _log.LOCK_AT, 0, 1),
        (FakeMsvcrt.LK_UNLCK, _log.LOCK_AT, size, 1),
    ]


def test_windows_retries_a_held_lock(tmp_path, windows):
    fake = windows(failures=2)
    target = tmp_path / "tokens.jsonl"
    _log.append({"kind": "mark"}, target)
    assert [mode for mode, *_ in fake.calls] == [2, 2, 2, 0]
    assert len(target.read_text(encoding="utf-8").splitlines()) == 1


def test_windows_gives_up_on_a_lock_held_past_the_wait(tmp_path, windows, monkeypatch):
    fake = windows(failures=1000)
    monkeypatch.setattr(_log, "LOCK_WAIT", 0)
    target = tmp_path / "tokens.jsonl"
    with pytest.raises(PermissionError):
        _log.append({"kind": "mark"}, target)
    assert [mode for mode, *_ in fake.calls] == [2]
    assert target.read_bytes() == b""


def test_windows_lock_error_propagates_without_writing(tmp_path, windows, monkeypatch):
    fake = windows(error=OSError("deadlock"))
    monkeypatch.setattr(_log, "LOCK_WAIT", 0)
    target = tmp_path / "tokens.jsonl"
    with pytest.raises(OSError, match="deadlock"):
        _log.append({"kind": "mark"}, target)
    assert len(fake.calls) == 1
    assert target.read_bytes() == b""


def test_windows_unlocks_when_the_write_fails(tmp_path, windows):
    fake = windows()
    target = tmp_path / "tokens.jsonl"
    target.write_bytes(b"")
    fd = os.open(target, os.O_RDONLY)
    try:
        with pytest.raises(OSError):
            _log._write(fd, b"line\n")
    finally:
        os.close(fd)
    assert [mode for mode, *_ in fake.calls] == [FakeMsvcrt.LK_NBLCK, FakeMsvcrt.LK_UNLCK]
    assert target.read_bytes() == b""


def test_elsewhere_the_line_is_written_without_a_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setitem(sys.modules, "msvcrt", None)
    target = tmp_path / "tokens.jsonl"
    _log.append({"kind": "mark"}, target)
    assert len(target.read_text(encoding="utf-8").splitlines()) == 1


def _lines(target, *rows):
    with target.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write((row if isinstance(row, str) else json.dumps(row)) + "\n")


MARK = {"kind": "mark", "harness": "codex", "session": "t1"}


def test_size_is_zero_without_a_log(tmp_path):
    assert _log.size(tmp_path / "tokens.jsonl") == 0


def test_size_is_zero_when_the_log_cannot_be_stated(tmp_path):
    (tmp_path / "content").write_text("a file, not a folder")
    assert _log.size(tmp_path / "content" / "tokens.jsonl") == 0


def test_size_is_the_files_length(tmp_path):
    target = tmp_path / "tokens.jsonl"
    _lines(target, MARK)
    assert _log.size(target) == target.stat().st_size


def test_marked_since_sees_only_lines_after_the_offset(tmp_path):
    target = tmp_path / "tokens.jsonl"
    _lines(target, MARK)
    after = _log.size(target)
    assert _log.marked_since("codex", "t1", after, target) is False
    _lines(target, MARK)
    assert _log.marked_since("codex", "t1", after, target) is True


def test_marked_since_ignores_other_sessions_and_checkpoints(tmp_path):
    target = tmp_path / "tokens.jsonl"
    _lines(
        target,
        {**MARK, "session": "t2"},
        {**MARK, "harness": "opencode"},
        {**MARK, "kind": "checkpoint"},
        "not json",
        "[1]",
        "",
    )
    assert _log.marked_since("codex", "t1", 0, target) is False


def test_a_subagents_mark_is_not_the_sessions(tmp_path):
    target = tmp_path / "tokens.jsonl"
    _lines(target, {**MARK, "agent": "a1"})
    assert _log.marked_since("codex", "t1", 0, target) is False
    _lines(target, {**MARK, "agent": None})
    assert _log.marked_since("codex", "t1", 0, target) is True


def test_marked_since_reads_from_the_start_when_the_log_shrank(tmp_path):
    target = tmp_path / "tokens.jsonl"
    _lines(target, MARK)
    assert _log.marked_since("codex", "t1", 10_000, target) is True


def test_marked_since_without_a_log_is_false(tmp_path):
    assert _log.marked_since("codex", "t1", 0, tmp_path / "tokens.jsonl") is False


def test_log_size_reads_the_projects_log(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path)
    _lines(tmp_path / "tokens.jsonl", MARK)
    assert tokens.log_size() == (tmp_path / "tokens.jsonl").stat().st_size


def test_checkpoint_records_the_effort(tmp_path, monkeypatch):
    transcript = tmp_path / "t.jsonl"
    message = {"id": "m1", "model": "m", "usage": {"output_tokens": 1}}
    row = {"type": "assistant", "effort": "high", "message": message}
    transcript.write_text(json.dumps(row) + "\n", encoding="utf-8")
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    tokens.checkpoint("claude-code", "abc", str(transcript), tmp_path)
    assert json.loads((tmp_path / "content" / "tokens.jsonl").read_text())["effort"] == "high"
