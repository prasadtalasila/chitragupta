import json
import os
import signal
import subprocess
import sys
import time

import pytest

from chitragupta.cli import enrich as enrich_cli
from chitragupta.cli import main as front
from chitragupta.core import events, runlock
from chitragupta.core.corpus.enrich import _docling_pool, run
from chitragupta.core.corpus.enrich.corpus import CorpusDoc
from chitragupta.core.corpus.enrich.embed_index import EmbedDone, EmbedReached
from tests.cli._same_dict import assert_same_lines, assert_stream
from tests.conftest import REPO_ROOT
from tests.kits.corpus import stub_enrich_corpus, stub_enrich_stage

DOCS = [
    CorpusDoc(citekey="a2024", title="A", pdf_path="a.pdf"),
    CorpusDoc(citekey="b2025", title="B", pdf_path="b.pdf"),
]


def docling(docs, _options):
    for done, doc in enumerate(docs, 1):
        _docling_pool.progress(done, len(docs), doc.citekey)
    return {"status": "ok", "detail": {doc.citekey: "ok" for doc in docs}}


def embed(docs, _options):
    for position, doc in enumerate(docs, 1):
        events.emit(
            EmbedReached(
                kind="embed_reached", position=position, total=len(docs), citekey=doc.citekey
            )
        )
        events.emit(EmbedDone(kind="embed_done", outcome="embedded", chunks=2))
    return {"status": "ok", "detail": "embedded"}


def failing(_docs, _options):
    raise RuntimeError("planted")


@pytest.fixture
def stages(isolated_config, monkeypatch):
    stub_enrich_corpus(monkeypatch, DOCS)
    stub_enrich_stage(monkeypatch, "docling", docling)
    stub_enrich_stage(monkeypatch, "embed", embed)
    stub_enrich_stage(monkeypatch, "bertopic", failing)
    return isolated_config


def json_run(argv, capsys):
    code = front.main(["enrich", *argv, "--json"])
    captured = capsys.readouterr()
    return code, [json.loads(line) for line in captured.out.splitlines()], captured.err


class TestTheStream:
    def test_a_run_renders_to_its_text_mode_twin(self, stages, capsys):
        lines = assert_same_lines("enrich", ["--stages", "docling,embed,bertopic,gone"], capsys)
        assert_stream(lines, "result", run.EnrichEvent)
        assert lines[-1]["errored"] == ["bertopic"]

    def test_the_result_is_the_payload_with_kind_first_and_the_verdicts_code(self, stages, capsys):
        code, lines, _err = json_run(["--stages", "docling,bertopic"], capsys)
        result = lines[-1]
        assert list(result)[:4] == ["kind", "verb", "command", "version"]
        assert result["command"] == (
            "python -m chitragupta.enrich --stages docling,bertopic --json"
        )
        assert result["command"] == lines[0]["command"]
        assert list(result)[-1] == "notes"
        assert code == run.enrich_verdict(result) == 1

    def test_each_stage_is_typed_and_docling_progress_is_a_progress_line(self, stages, capsys):
        _code, lines, err = json_run(["--stages", "docling,embed"], capsys)
        assert_stream(lines, "result", run.EnrichEvent)
        progress = [line for line in lines if line["kind"] == "progress"]
        assert progress == [
            {"kind": "progress", "stage": "docling", "done": 1, "total": 2, "item": "a2024"},
            {"kind": "progress", "stage": "docling", "done": 2, "total": 2, "item": "b2025"},
        ]
        kinds = [line["kind"] for line in lines]
        assert kinds.count("embed_reached") == kinds.count("embed_done") == 2
        assert err == ""

    def test_text_mode_prints_a_progress_line_as_say_did(self, capsys):
        enrich_cli.render_event(
            {"kind": "progress", "stage": "docling", "done": 3, "total": 9, "item": "k"}
        )
        assert capsys.readouterr() == ("  [3/9] k\n", "")


class TestTheTerminalLine:
    def test_a_held_lock_is_a_refusal_line_with_exit_two(self, stages, capsys):
        with runlock.pipeline_lock(stages.PIPELINE_LOCK_PATH):
            code, lines, err = json_run(["--stages", "embed"], capsys)
        assert_stream(lines, "refusal", run.EnrichEvent)
        assert (code, lines[-1]["refusal"]["reason"]) == (2, "writer_busy")
        assert err == f"  {lines[-1]['refusal']['message']}\n"

    def test_a_refused_scope_is_a_refusal_line_with_exit_three(self, stages, tmp_path, capsys):
        draft = tmp_path / "chapter.md"
        draft.write_text("A claim [@a2024].\n", encoding="utf-8")
        code, lines, _err = json_run(["--stages", "embed", "--for-draft", str(draft)], capsys)
        assert_stream(lines, "refusal", run.EnrichEvent)
        assert (code, lines[-1]["refusal"]["reason"]) == (3, "refused")

    def test_no_ledger_is_a_refusal_line(self, isolated_config, capsys):
        code, lines, _err = json_run(["--stages", "embed"], capsys)
        assert_stream(lines, "refusal", run.EnrichEvent)
        assert (code, lines[-1]["refusal"]["reason"]) == (1, "no_ledger")

    def test_a_keyboard_interrupt_in_a_stage_is_the_interrupted_line_and_130(
        self, stages, monkeypatch, capsys
    ):
        def interrupted(_docs, _options):
            raise KeyboardInterrupt

        stub_enrich_stage(monkeypatch, "embed", interrupted)
        code, lines, _err = json_run(["--stages", "docling,embed"], capsys)
        assert_stream(lines, "interrupted", run.EnrichEvent)
        assert lines[-2] == {"kind": "stage", "name": "embed"}
        assert code == 130

    def test_an_uncaught_exception_is_an_error_line_then_the_traceback(
        self, isolated_config, monkeypatch, capsys
    ):
        from chitragupta.core.corpus.enrich import corpus

        def broken():
            raise OSError("planted")

        monkeypatch.setattr(corpus, "build_corpus", broken)
        with pytest.raises(OSError, match="planted"):
            front.main(["enrich", "--json"])
        lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
        assert_stream(lines, "error", run.EnrichEvent)
        assert lines[-1] == {"kind": "error", "message": "OSError: planted"}


SLOW_STAGE = """
import pathlib, signal, sys, time
signal.signal(signal.SIGINT, signal.default_int_handler)
from chitragupta.core.corpus.enrich import corpus, stages
corpus.build_corpus = lambda: []
def embed(docs, options):
    pathlib.Path("embedding").touch()
    time.sleep(30)
stages.STAGE_FUNCS["embed"] = embed
sys.argv = ["enrich", "--stages", "embed", "--json"]
from chitragupta.cli.enrich import main
raise SystemExit(main())
"""


@pytest.mark.skipif(sys.platform == "win32", reason="no SIGINT to a child process on Windows")
def test_sigint_during_a_stage_ends_the_stream_with_interrupted_and_130(tmp_path):
    (tmp_path / "config.toml").write_text('[content]\ndir = "content"\n', encoding="utf-8")
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("CONFIG_PATH", "CHITRAGUPTA_PROJECT") and not key.startswith("COV")
    }
    env["PYTHONPATH"] = str(REPO_ROOT)
    child = subprocess.Popen(
        [sys.executable, "-c", SLOW_STAGE],
        cwd=tmp_path,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    seen = []
    while not seen or seen[-1]["kind"] != "stage":
        line = child.stdout.readline()
        assert line, (seen, child.stderr.read())
        seen.append(json.loads(line))
    while not (tmp_path / "embedding").exists():
        assert child.poll() is None
        time.sleep(0.02)
    child.send_signal(signal.SIGINT)
    rest, _err = child.communicate(timeout=60)
    lines = seen + [json.loads(line) for line in rest.splitlines()]
    assert_stream(lines, "interrupted", run.EnrichEvent)
    assert lines[-1] == {"kind": "interrupted", "detail": "stopped by SIGINT"}
    assert child.returncode == 130
