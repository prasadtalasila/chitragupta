import json
import multiprocessing
import os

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


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="chmod is not enforced")
def test_checkpoint_swallows_unwritable_content(tmp_path, monkeypatch, capsys):
    transcript = tmp_path / "t.jsonl"
    transcript.write_text("")
    content = tmp_path / "content"
    content.mkdir()
    content.chmod(0o500)
    monkeypatch.setattr(config, "CONTENT_DIR", content)
    try:
        assert tokens.checkpoint("claude-code", "abc", str(transcript), tmp_path) is None
    finally:
        content.chmod(0o700)
    assert not (content / "tokens.jsonl").exists()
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
