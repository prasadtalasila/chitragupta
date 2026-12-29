import json
import os
import signal
import subprocess
import sys
import time
import types

import pytest

from chitragupta.cli import main as front
from chitragupta.core import runlock
from chitragupta.core.corpus import bib_reader, logging_setup, pdf_text
from chitragupta.core.corpus import sync as core_sync
from tests.cli._same_dict import assert_same_lines, assert_stream
from tests.conftest import REPO_ROOT
from tests.kits.corpus import fake_extract_text_factory

BIB = """
@article{smith_example_2024,
  title = {An Example Paper},
  author = {Smith, Jane},
  year = {2024},
  file = {paper.pdf:paper.pdf:application/pdf},
}

@misc{noauthor_page_nodate,
  title = {A Page With No Author},
}

@article{doe_broken_2023,
  title = {A Paper That Fails to Parse},
  author = {Doe, John},
  year = {2023},
  file = {broken.pdf:broken.pdf:application/pdf},
}
"""


def parsed_lines(out):
    return [json.loads(line) for line in out.splitlines()]


@pytest.fixture
def corpus(isolated_config, monkeypatch):
    isolated_config.BIB_FILE_PATH.write_text(BIB, encoding="utf-8")
    bib_dir = isolated_config.BIB_FILE_PATH.parent
    (bib_dir / "paper.pdf").write_bytes(b"%PDF-1.4 good content")
    (bib_dir / "broken.pdf").write_bytes(b"%PDF-1.4 broken content")
    monkeypatch.setattr(pdf_text, "is_available", lambda: True)
    monkeypatch.setattr(logging_setup, "configure", lambda: None)
    monkeypatch.setattr(core_sync, "time", types.SimpleNamespace(monotonic=lambda: 0.0))
    monkeypatch.setattr(
        pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
    )
    return isolated_config


@pytest.fixture
def pool(corpus, monkeypatch):
    fake = fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})

    def extract_one(job):
        pdf_path, citekey, _threads = job
        try:
            return citekey, str(fake(pdf_path, citekey)), None
        except pdf_text.ExtractionError as exc:
            return citekey, None, exc

    monkeypatch.setattr(pdf_text, "extract_one", extract_one)
    monkeypatch.setattr(pdf_text, "resolve_workers", lambda count, docling: (2, None))
    return corpus


def json_run(argv, capsys):
    code = front.main(["corpus", "sync", *argv, "--json"])
    captured = capsys.readouterr()
    return code, parsed_lines(captured.out), captured.err


class TestTheStream:
    def test_a_run_renders_to_its_text_mode_twin(self, corpus, capsys):
        lines = assert_same_lines("corpus sync", ["--reparse"], capsys)
        assert_stream(lines, "result", core_sync.SyncEvent)
        assert lines[-1]["failed"] == 1

    def test_the_start_line_and_the_result_carry_the_envelope(self, corpus, capsys):
        code, lines, _err = json_run(["--remove-stale"], capsys)
        command = "python -m chitragupta.corpus sync --remove-stale --json"
        assert (lines[0]["verb"], lines[0]["command"]) == ("corpus sync", command)
        result = lines[-1]
        assert list(result)[:4] == ["kind", "verb", "command", "version"]
        assert {key: result[key] for key in ("verb", "command", "version")} == {
            key: lines[0][key] for key in ("verb", "command", "version")
        }
        assert list(result)[-1] == "notes"
        assert code == core_sync.sync_verdict(result) == 1

    def test_a_notice_is_a_line_on_stdout_and_not_on_stderr(self, corpus, capsys):
        _code, lines, err = json_run([], capsys)
        notices = [line["text"] for line in lines if line["kind"] == "notice"]
        assert notices
        assert not [text for text in notices if text in err]

    def test_each_document_is_a_typed_line_in_bib_order(self, corpus, capsys):
        _code, lines, _err = json_run([], capsys)
        listed = [(line["kind"], line["citekey"]) for line in lines if "citekey" in line]
        assert listed == [("no_pdf", "noauthor_page_nodate"), ("parsed", "smith_example_2024")]


class TestProgress:
    def test_a_pool_run_has_one_progress_line_per_document_before_the_parsed_ones(
        self, pool, capsys
    ):
        _code, lines, _err = json_run([], capsys)
        assert_stream(lines, "result", core_sync.SyncEvent)
        kinds = [line["kind"] for line in lines]
        progress = [line for line in lines if line["kind"] == "progress"]
        assert sorted(line["done"] for line in progress) == [1, 2]
        assert {line["total"] for line in progress} == {2}
        assert {line["citekey"]: line["outcome"] for line in progress} == {
            "smith_example_2024": "parsed",
            "doe_broken_2023": "failed",
        }
        assert list(progress[0]) == ["kind", "done", "total", "citekey", "outcome"]
        assert kinds.index("parsing") < kinds.index("progress")
        assert max(i for i, kind in enumerate(kinds) if kind == "progress") < kinds.index("parsed")

    def test_a_pool_run_renders_to_its_text_mode_twin(self, pool, capsys):
        assert_same_lines("corpus sync", ["--reparse"], capsys)

    def test_text_mode_prints_no_line_for_it(self, capsys):
        from chitragupta.cli.corpus import sync

        sync.render_event(
            {"kind": "progress", "done": 1, "total": 2, "citekey": "k", "outcome": "parsed"}
        )
        assert capsys.readouterr() == ("", "")

    def test_a_backend_that_vanished_is_its_own_outcome(self, pool, monkeypatch, capsys):
        def vanished(job):
            return job[1], None, pdf_text.BackendUnavailable("gone")

        monkeypatch.setattr(pdf_text, "extract_one", vanished)
        _code, lines, _err = json_run([], capsys)
        outcomes = {line["outcome"] for line in lines if line["kind"] == "progress"}
        assert outcomes == {"backend_unavailable"}


class TestTheTerminalLine:
    def test_a_held_lock_is_a_refusal_line_with_exit_two(self, corpus, capsys):
        with runlock.pipeline_lock(corpus.PIPELINE_LOCK_PATH):
            code, lines, err = json_run([], capsys)
        assert_stream(lines, "refusal", core_sync.SyncEvent)
        assert len(lines) == 2
        assert code == 2
        assert lines[-1]["refusal"]["reason"] == "writer_busy"
        assert lines[-1]["refusal"]["exit_code"] == 2
        assert err == f"  {lines[-1]['refusal']['message']}\n"

    def test_a_prune_refused_after_the_run_began_follows_its_events(self, corpus, capsys):
        json_run([], capsys)
        corpus.BIB_FILE_PATH.write_text("", encoding="utf-8")
        code, lines, err = json_run(["--remove-stale"], capsys)
        assert_stream(lines, "refusal", core_sync.SyncEvent)
        assert [line["kind"] for line in lines][1:3] == ["bib_reading", "bib_found"]
        assert (code, lines[-1]["refusal"]["reason"]) == (1, "conflict")
        assert "Refusing to prune" in err

    def test_a_keyboard_interrupt_is_the_interrupted_line_and_130(
        self, corpus, monkeypatch, capsys
    ):
        def interrupt(pdf_path, citekey):
            raise KeyboardInterrupt

        monkeypatch.setattr(pdf_text, "extract_text", interrupt)
        code, lines, _err = json_run(["--reparse"], capsys)
        assert_stream(lines, "interrupted", core_sync.SyncEvent)
        assert lines[-1] == {"kind": "interrupted", "detail": "stopped by SIGINT"}
        assert code == 130

    def test_a_ctrl_break_reads_as_sigint_while_it_runs_and_is_let_go_after(
        self, corpus, monkeypatch, capsys
    ):
        if not hasattr(signal, "SIGBREAK"):
            monkeypatch.setattr(signal, "SIGBREAK", signal.SIGUSR1, raising=False)
        before = signal.getsignal(signal.SIGBREAK)
        seen = []

        def interrupt(pdf_path, citekey):
            seen.append(signal.getsignal(signal.SIGBREAK))
            raise KeyboardInterrupt

        monkeypatch.setattr(pdf_text, "extract_text", interrupt)
        code, lines, _err = json_run(["--reparse"], capsys)
        assert seen == [signal.default_int_handler] and code == 130
        assert lines[-1]["kind"] == "interrupted"
        assert signal.getsignal(signal.SIGBREAK) is before

    def test_with_no_ctrl_break_the_run_is_unchanged(self, corpus, monkeypatch, capsys):
        monkeypatch.delattr(signal, "SIGBREAK", raising=False)
        code, lines, _err = json_run([], capsys)
        assert lines[-1]["kind"] == "result" and code == 1

    def test_an_uncaught_exception_is_an_error_line_then_the_traceback(
        self, corpus, monkeypatch, capsys
    ):
        def broken():
            raise RuntimeError("a bug")

        monkeypatch.setattr(bib_reader, "read_library", broken)
        with pytest.raises(RuntimeError):
            front.main(["corpus", "sync", "--json"])
        lines = parsed_lines(capsys.readouterr().out)
        assert_stream(lines, "error", core_sync.SyncEvent)
        assert lines[-1] == {"kind": "error", "message": "RuntimeError: a bug"}

    def test_a_missing_bib_file_is_a_refusal(self, corpus, capsys):
        corpus.BIB_FILE_PATH.unlink()
        code, lines, err = json_run([], capsys)
        assert (code, lines[-1]["kind"]) == (1, "refusal")
        assert err.startswith("No bib file at")


SLOW_PDFTOTEXT = '#!/bin/sh\n: > "$0.$$"\nexec sleep 20\n'

PROJECT_CONFIG = """[bib]
path = "papers/bibliography.bib"

[content]
dir = "content"

[parser]
backend = "pdftotext"
workers = 2
"""


def _slow_project(root):
    papers = root / "papers"
    papers.mkdir(parents=True)
    (root / "config.toml").write_text(PROJECT_CONFIG, encoding="utf-8")
    entries = []
    for name in ("smith_example_2024", "doe_broken_2023"):
        (papers / f"{name}.pdf").write_bytes(b"%PDF-1.4 planted")
        entries.append(
            f"@article{{{name},\n  title = {{Planted}},\n"
            f"  file = {{{name}.pdf:{name}.pdf:application/pdf}},\n}}\n"
        )
    (papers / "bibliography.bib").write_text("\n".join(entries), encoding="utf-8")
    slow = root / "slowbin"
    slow.mkdir()
    (slow / "pdftotext").write_text(SLOW_PDFTOTEXT, encoding="utf-8")
    (slow / "pdftotext").chmod(0o755)
    return slow


@pytest.mark.skipif(sys.platform == "win32", reason="no SIGINT to a child process on Windows")
def test_sigint_during_the_pool_ends_the_stream_with_interrupted_and_130(tmp_path):
    project = tmp_path / "project"
    slow = _slow_project(project)
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("CONFIG_PATH", "CHITRAGUPTA_PROJECT") and not key.startswith("COV")
    }
    env["PATH"] = f"{slow}{os.pathsep}{env.get('PATH', '')}"
    env["PYTHONPATH"] = str(REPO_ROOT)
    child = subprocess.Popen(
        [sys.executable, "-m", "chitragupta", "corpus", "sync", "--json"],
        cwd=project,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    seen = []
    while not seen or seen[-1]["kind"] != "parsing":
        line = child.stdout.readline()
        assert line, (seen, child.stderr.read())
        seen.append(json.loads(line))
    while len(list(slow.glob("pdftotext.*"))) < 2:
        assert child.poll() is None
        time.sleep(0.02)
    child.send_signal(signal.SIGINT)
    rest, _err = child.communicate(timeout=60)
    lines = seen + parsed_lines(rest)
    assert_stream(lines, "interrupted", core_sync.SyncEvent)
    assert lines[-1]["detail"] == "0/2 document(s) parsed"
    assert child.returncode == 130
