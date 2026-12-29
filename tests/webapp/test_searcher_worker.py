import io
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.overlap import chroma
from chitragupta.core.corpus.enrich import _index_reader, embed_index
from chitragupta.core.draft import query
from chitragupta.webapp import _jobs, _searcher, _searcher_worker
from chitragupta.webapp._searcher_worker import serve
from chitragupta.webapp._spare_worker import ORPHANED, framed, read_frame
from tests.conftest import run_python
from tests.core.corpus.test_enrich_embed_index import fake_enrich_deps  # noqa: F401


def sent(*requests):
    return io.BytesIO(b"".join(framed(request) for request in requests))


WAIT = 30


def kept(reader, writer):
    serve(reader, writer, lambda _code: None)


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
    kept(sent({"query": "a"}, {"query": "b"}), writer)
    assert answers(writer) == [("ok", {"query": "a"}), ("ok", {"query": "b"})]


def test_a_rebuilt_index_is_looked_for_before_each_search(searched):
    kept(sent({"query": "a"}, {"query": "b"}), io.BytesIO())
    assert searched == ["reopen", {"query": "a"}, "reopen", {"query": "b"}]


@pytest.mark.parametrize("cut", [2, 6])
def test_a_request_cut_short_is_no_request(searched, cut):
    kept(io.BytesIO(framed({"query": "a"})[:cut]), io.BytesIO())
    assert searched == []


def test_a_refusal_is_an_answer_and_the_next_request_is_served(monkeypatch, isolated_config):
    monkeypatch.setattr(embed_index, "reopen", lambda: None)
    writer = io.BytesIO()
    kept(sent({"query": "a"}, {"query": "b"}), writer)
    found = answers(writer)
    assert [kind for kind, _ in found] == ["raised", "raised"]
    assert found[0][1][1] == "NoLedger"


@pytest.fixture
def gated(monkeypatch):
    started, release = threading.Event(), threading.Event()

    def search(**kwargs):
        if kwargs.get("held", True):
            started.set()
            assert release.wait(WAIT)
        return kwargs

    monkeypatch.setattr(embed_index, "reopen", lambda: None)
    monkeypatch.setattr(query, "build_query_run", search)
    return started, release


class Pipes:
    def __init__(self):
        asked, self.ask = os.pipe()
        answered, told = os.pipe()
        self.reader, self.writer = os.fdopen(asked, "rb"), os.fdopen(told, "wb")
        self.answers = os.fdopen(answered, "rb")
        self.left, self.gone = [], threading.Event()
        self.worker = threading.Thread(target=serve, args=(self.reader, self.writer, self.leave))

    def leave(self, code):
        self.left.append(code)
        self.gone.set()

    def send(self, *requests):
        os.write(self.ask, b"".join(framed(request) for request in requests))

    def end(self):
        os.close(self.ask)

    def finish(self):
        self.worker.join(WAIT)
        for pipe in (self.reader, self.writer, self.answers):
            pipe.close()


def test_a_search_running_when_its_server_goes_ends_the_helper(gated):
    started, release = gated
    pipes = Pipes()
    pipes.send({"query": "a"})
    pipes.worker.start()
    assert started.wait(WAIT)
    pipes.end()
    assert pipes.gone.wait(WAIT)
    release.set()
    pipes.finish()
    assert pipes.left == [ORPHANED]


def test_input_that_ends_between_searches_ends_the_helper_the_normal_way(searched):
    pipes = Pipes()
    pipes.worker.start()
    pipes.send({"query": "a"})
    assert read_frame(pipes.answers) == ("ok", {"query": "a"})
    pipes.end()
    pipes.finish()
    assert not pipes.worker.is_alive()
    assert pipes.left == []


def test_two_requests_sent_back_to_back_are_each_answered_in_order(searched):
    pipes = Pipes()
    pipes.worker.start()
    pipes.send({"query": "a"}, {"query": "b"})
    found = [read_frame(pipes.answers), read_frame(pipes.answers)]
    pipes.end()
    pipes.finish()
    assert found == [("ok", {"query": "a"}), ("ok", {"query": "b"})]
    assert pipes.left == []


def test_input_that_ends_with_the_second_of_two_requests_unanswered_ends_the_helper(gated):
    started, release = gated
    pipes = Pipes()
    pipes.worker.start()
    pipes.send({"query": "a", "held": False}, {"query": "b"})
    assert read_frame(pipes.answers) == ("ok", {"query": "a", "held": False})
    assert started.wait(WAIT)
    pipes.end()
    assert pipes.gone.wait(WAIT)
    release.set()
    pipes.finish()
    assert pipes.left == [ORPHANED]


@pytest.fixture
def opened(isolated_config, fake_enrich_deps, monkeypatch):  # noqa: F811
    config.CHROMA_DIR.mkdir(parents=True)
    index = config.CHROMA_DIR / "chroma.sqlite3"
    index.write_text("one", encoding="utf-8")
    forgotten = []
    monkeypatch.setattr(chroma, "forget_open_indexes", lambda: forgotten.append(1))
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
    monkeypatch.setattr(config, "PROJECT_ROOT", Path(__file__).parents[2])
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


def test_an_interrupted_searcher_worker_exits_without_a_traceback(monkeypatch):
    def interrupted(*_args):
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "dup", lambda _fd: 9)
    monkeypatch.setattr(os, "fdopen", lambda _fd, _mode: io.BytesIO())
    monkeypatch.setattr(os, "dup2", lambda _fd, _to: None)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"")))
    monkeypatch.setattr(sys, "stdout", sys.stdout)
    monkeypatch.setattr(_searcher_worker, "serve", interrupted)
    with pytest.raises(SystemExit) as ended:
        _searcher_worker.main()
    assert ended.value.code == 130
