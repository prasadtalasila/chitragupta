import io
import os
import subprocess
import sys

import pytest

from chitragupta.core import config, overlap_chroma
from chitragupta.core.corpus.enrich import _index_reader, embed_index
from chitragupta.core.draft import query
from chitragupta.webapp import _jobs, _searcher, _searcher_worker
from chitragupta.webapp._searcher_worker import serve
from chitragupta.webapp._spare_worker import framed, read_frame
from tests.conftest import run_python
from tests.core.corpus.test_enrich_embed_index import fake_enrich_deps  # noqa: F401


def sent(*requests):
    return io.BytesIO(b"".join(framed(request) for request in requests))


def answers(writer):
    writer.seek(0)
    found = []
    while (answer := read_frame(writer)) is not None:
        found.append(answer)
    return found


@pytest.fixture
def searched(monkeypatch):
    seen = []
    monkeypatch.setattr(embed_index, "reopen", lambda: seen.append("reopen"))
    monkeypatch.setattr(query, "build_query_run", lambda **kwargs: seen.append(kwargs) or kwargs)
    return seen


def test_it_answers_each_request_and_ends_when_there_are_no_more(searched):
    writer = io.BytesIO()
    serve(sent({"query": "a"}, {"query": "b"}), writer)
    assert answers(writer) == [("ok", {"query": "a"}), ("ok", {"query": "b"})]


def test_a_rebuilt_index_is_looked_for_before_each_search(searched):
    serve(sent({"query": "a"}, {"query": "b"}), io.BytesIO())
    assert searched == ["reopen", {"query": "a"}, "reopen", {"query": "b"}]


@pytest.mark.parametrize("cut", [2, 6])
def test_a_request_cut_short_is_no_request(searched, cut):
    serve(io.BytesIO(framed({"query": "a"})[:cut]), io.BytesIO())
    assert searched == []


def test_a_refusal_is_an_answer_and_the_next_request_is_served(monkeypatch, isolated_config):
    monkeypatch.setattr(embed_index, "reopen", lambda: None)
    writer = io.BytesIO()
    serve(sent({"query": "a"}, {"query": "b"}), writer)
    found = answers(writer)
    assert [kind for kind, _ in found] == ["raised", "raised"]
    assert found[0][1][1] == "NoLedger"


@pytest.fixture
def opened(isolated_config, fake_enrich_deps, monkeypatch):  # noqa: F811
    config.CHROMA_DIR.mkdir(parents=True)
    index = config.CHROMA_DIR / "chroma.sqlite3"
    index.write_text("one", encoding="utf-8")
    forgotten = []
    monkeypatch.setattr(overlap_chroma, "forget_open_indexes", lambda: forgotten.append(1))
    return index, forgotten, _index_reader._client(str(config.CHROMA_DIR))


def test_an_unchanged_index_stays_open(opened):
    _, forgotten, client = opened
    embed_index.reopen()
    assert _index_reader._client(str(config.CHROMA_DIR)) is client
    assert forgotten == []


@pytest.mark.parametrize("change", [lambda f: f.write_text("two!"), lambda f: f.unlink()])
def test_a_rebuilt_index_is_opened_afresh_and_the_model_kept(opened, change):
    index, forgotten, client = opened
    model = _index_reader._model("m")
    change(index)
    embed_index.reopen()
    assert _index_reader._client(str(config.CHROMA_DIR)) is not client
    assert _index_reader._model("m") is model
    assert forgotten == [1]
    embed_index.reopen()
    assert forgotten == [1]


def test_a_real_child_answers_and_exits_when_its_input_closes(isolated_config, monkeypatch):
    child = _searcher.start(_jobs.environment())
    try:
        child.stdin.write(framed({"query": "a", "semantic": False}))
        child.stdin.flush()
        kind, value = read_frame(child.stdout)
        assert (kind, value[1]) == ("raised", "NoLedger")
        child.stdin.close()
        assert child.wait(timeout=30) == 0
    finally:
        child.kill()
        child.wait()
        child.stdout.close()


def test_the_worker_imports_no_core_before_it_is_asked():
    code = (
        "import sys, chitragupta.webapp._searcher_worker;"
        "print(any(name.startswith('chitragupta.core') for name in sys.modules))"
    )
    done = run_python("-c", code, check=True)
    assert done.stdout.strip() == "False"


def test_main_keeps_fd_1_for_the_answers_and_sends_prints_to_stderr(monkeypatch):
    seen = []
    channel = io.BytesIO()
    channel.close = lambda: seen.append("closed")
    monkeypatch.setattr(os, "dup", lambda fd: seen.append(("dup", fd)) or 9)
    monkeypatch.setattr(os, "fdopen", lambda fd, mode: seen.append(("fdopen", fd, mode)) or channel)
    monkeypatch.setattr(os, "dup2", lambda fd, to: seen.append(("dup2", fd, to)))
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"")))
    monkeypatch.setattr(_searcher_worker, "serve", lambda reader, writer: seen.append(writer))
    monkeypatch.setattr(sys, "stdout", sys.stdout)
    _searcher_worker.main()
    assert sys.stdout is sys.stderr
    assert seen == [("dup", 1), ("fdopen", 9, "wb"), ("dup2", 2, 1), channel, "closed"]
