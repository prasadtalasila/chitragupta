import asyncio
import dataclasses
import io
import os
import pickle
import sys
import threading
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from chitragupta.core import config, results
from chitragupta.core.draft.spec._read import SpecProblems
from chitragupta.core.policy.scope import READ
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.webapp import _executor, _routes, _spare, _spare_worker
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import review_reads
from tests.webapp import _spare_builders as builders

PORT = 8123
TOKEN = "t" * 43
AUTH = {"Authorization": f"Bearer {TOKEN}"}
BASE = f"http://127.0.0.1:{PORT}"
WAIT = 60
WARM = ("tests.webapp._spare_builders",)


class Child:
    def __init__(self, out=b"", code=0):
        self.out, self.returncode = out, code
        self.sent = None
        self.killed = self.waited = False

    def poll(self):
        return None if not self.killed else -9

    def communicate(self, sent):
        self.sent = sent
        return self.out, None

    def kill(self):
        self.killed = True

    def wait(self):
        self.waited = True


class Spawner:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.children = []
        self.envs = []

    def __call__(self, warm, env):
        child = Child(*self.answers.pop(0)) if self.answers else Child()
        self.children.append((warm, child))
        self.envs.append(env)
        return child


def _answer(value):
    return pickle.dumps(("ok", value))


@pytest.fixture
def spares():
    made = _spare.Spares(WARM)
    yield made
    made.close()


def test_a_slow_read_runs_in_a_fresh_process_rooted_at_the_project(spares):
    first = spares.run(builders.where, {"draft": "d.md", "write_scope": READ})
    second = spares.run(builders.where, {})
    assert first["pid"] != os.getpid()
    assert first["pid"] != second["pid"]
    assert first["project"] == str(config.PROJECT_ROOT)
    assert first["kwargs"] == {"draft": "d.md", "write_scope": READ}
    assert first["loaded"] == ["tests.webapp._spare_builders"]


def test_a_refusal_in_the_child_is_raised_as_itself_with_its_fields(spares):
    with pytest.raises(NotFound, match="no such draft") as raised:
        spares.run(builders.missing, {})
    assert raised.value.exit_code == 3
    with pytest.raises(SpecProblems) as problems:
        spares.run(builders.unparsed, {})
    assert problems.value.problems == ["no title"]
    assert str(problems.value).startswith("[spec] no title")


def test_an_answer_that_cannot_be_sent_back_is_said_so(spares):
    with pytest.raises(RuntimeError, match="could not be sent back"):
        spares.run(builders.lock, {})


def test_a_child_that_ends_without_an_answer_is_said_so(spares):
    with pytest.raises(_spare.Ended, match=r"exit code 3"):
        spares.run(builders.ended, {})


def test_a_spare_is_started_ahead_and_replaced_as_each_read_takes_one():
    spawner = Spawner((_answer(1),), (_answer(2),))
    spares = _spare.Spares(WARM, spawn=spawner)
    spares.prime()
    spares.prime()
    assert len(spawner.children) == 1
    assert spares.run(builders.where, {"k": 1}) == 1
    assert len(spawner.children) == 2
    assert pickle.loads(spawner.children[0][1].sent) == (
        builders.where.__module__,
        "where",
        {"k": 1},
    )
    assert spares.run(builders.where, {}) == 2
    assert [warm for warm, _ in spawner.children] == [WARM] * 3
    spares.close()
    assert spawner.children[2][1].killed and spawner.children[2][1].waited
    assert not spawner.children[0][1].killed


def test_a_read_with_no_spare_ready_starts_one_and_leaves_another():
    spawner = Spawner((_answer("x"),))
    spares = _spare.Spares(WARM, spawn=spawner)
    assert spares.run(builders.where, {}) == "x"
    assert len(spawner.children) == 2
    spares.close()


def test_a_spare_that_died_while_waiting_is_replaced_not_used():
    spawner = Spawner((b"",), (_answer("fresh"),))
    spares = _spare.Spares(WARM, spawn=spawner)
    spares.prime()
    spawner.children[0][1].kill()
    assert spares.run(builders.where, {}) == "fresh"
    assert spawner.children[0][1].sent is None
    spares.close()


def test_a_spare_started_under_another_environment_is_ended_not_used(monkeypatch):
    spawner = Spawner((b"",), (_answer("fresh"),))
    spares = _spare.Spares(WARM, spawn=spawner)
    spares.prime()
    monkeypatch.setenv("PATH", "/nowhere")
    assert spares.run(builders.where, {}) == "fresh"
    stale = spawner.children[0][1]
    assert stale.sent is None and stale.killed and stale.waited
    assert spawner.envs[1]["PATH"] == "/nowhere" != spawner.envs[0]["PATH"]
    spares.close()


def test_a_closed_lane_starts_nothing_and_refuses_a_read():
    spawner = Spawner()
    spares = _spare.Spares(WARM, spawn=spawner)
    spares.close()
    spares.prime()
    with pytest.raises(Conflict, match="stopping"):
        spares.run(builders.where, {})
    assert spawner.children == []


def test_close_ends_a_running_child():
    spares = _spare.Spares(WARM, spawn=Spawner())
    running = Child()
    spares._running.add(running)
    spares.close()
    assert running.killed and running.waited


def test_a_raised_answer_is_rebuilt_by_class_arguments_and_fields():
    spawner = Spawner((pickle.dumps(_spare_worker.raised(SpecProblems(["a"], "b"))),))
    spares = _spare.Spares(WARM, spawn=spawner)
    with pytest.raises(SpecProblems) as raised:
        spares.run(builders.where, {})
    assert raised.value.problems == ["a"]
    spares.close()


def test_a_nested_class_is_found_by_its_qualified_name():
    exc = _spare.rebuilt(__name__, "Outer.Inner", ("m",), {"n": 1})
    assert (type(exc), exc.args, exc.n) == (Outer.Inner, ("m",), 1)


class Outer:
    class Inner(Exception):
        pass


def test_the_warmed_modules_are_the_slow_routes_builders_modules():
    assert _spare.modules_of([builders.where, builders.missing, dataclasses.replace]) == (
        "dataclasses",
        "tests.webapp._spare_builders",
    )
    assert _routes.spare_modules() == (
        "chitragupta.core.draft.authorship._record",
        "chitragupta.core.draft.render",
        "chitragupta.core.review.agenda",
        "chitragupta.core.review.citation_provenance",
        "chitragupta.core.review.claim_support",
        "chitragupta.core.review.uncited_prose",
        "chitragupta.core.review.verbatim_cards",
        "chitragupta.core.review.verbatim_check._scan_cmd",
        "chitragupta.webapp._routes.declare_authored",
        "chitragupta.webapp._routes.project_authored",
    )


def test_serve_imports_the_warm_modules_then_answers_one_call(monkeypatch):
    monkeypatch.delitem(sys.modules, "tests.webapp._spare_builders")
    sent = io.BytesIO(pickle.dumps((builders.__name__, "missing", {})))
    out = io.BytesIO()
    _spare_worker.serve(WARM, sent, out)
    assert "tests.webapp._spare_builders" in sys.modules
    kind, (module, name, args, state) = pickle.loads(out.getvalue())
    assert (kind, module, name, args, state) == (
        "raised",
        "chitragupta.core.refusals",
        "NotFound",
        ("no such draft",),
        {"exit_code": 3},
    )


def test_serve_writes_nothing_when_the_server_closes_the_pipe_first():
    out = io.BytesIO()
    _spare_worker.serve((), io.BytesIO(), out)
    assert out.getvalue() == b""


def test_main_keeps_fd_1_for_the_answer_and_sends_prints_to_stderr(monkeypatch):
    seen = []
    channel = io.BytesIO()
    channel.close = lambda: seen.append("closed")
    monkeypatch.setattr(os, "dup", lambda fd: seen.append(("dup", fd)) or 9)
    monkeypatch.setattr(os, "fdopen", lambda fd, mode: seen.append(("fdopen", fd, mode)) or channel)
    monkeypatch.setattr(os, "dup2", lambda fd, to: seen.append(("dup2", fd, to)))
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"")))
    monkeypatch.setattr(
        _spare_worker, "serve", lambda warm, reader, writer: seen.append((warm, writer))
    )
    stdout = sys.stdout
    _spare_worker.main(["m"])
    assert sys.stdout is sys.stderr
    sys.stdout = stdout
    assert seen == [("dup", 1), ("fdopen", 9, "wb"), ("dup2", 2, 1), (["m"], channel), "closed"]


@pytest.fixture
def held_app(app_dir, sessions, monkeypatch, tmp_path):
    gate = tmp_path / "gate"
    monkeypatch.setitem(results.REGISTRY, "review support", [builders.held])
    slow = dataclasses.replace(
        next(route for route in review_reads.ROUTES if route.path == "/api/review/support"),
        builder=builders.held,
        arguments=lambda _query: {"gate": str(gate)},
    )
    monkeypatch.setattr(review_reads, "ROUTES", (slow,))
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built, slow.path, gate
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


def test_a_core_call_answers_while_a_slow_read_runs(held_app):
    app, path, gate = held_app
    core = app.app.state.core

    async def body():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url=BASE, headers=AUTH) as client:
            slow = asyncio.create_task(client.get(path, params={"draft": "content/drafts/x.md"}))
            await asyncio.sleep(0.2)
            started = time.monotonic()
            quick = await _executor.submit(core, threading.current_thread)
            waited = time.monotonic() - started
            assert not slow.done()
            gate.write_text("go", encoding="utf-8")
            return quick, waited, await slow

    quick, waited, slow = asyncio.run(body())
    assert quick.name == f"{_executor.THREAD_NAME}_0"
    assert waited < 5
    assert slow.status_code == 200
    assert slow.json()["pid"] != os.getpid()


def test_the_lifespan_primes_a_spare_and_ends_it(held_app, monkeypatch):
    app, _, _ = held_app
    spares = app.app.state.spares
    with TestClient(app, base_url=BASE) as client:
        assert client.get("/api/status", headers=AUTH).status_code == 200
        ready = spares._ready
        assert ready is not None and ready.poll() is None
    assert ready.wait(WAIT) is not None
    assert spares._ready is None


def test_a_slow_read_refuses_a_changed_config_file(held_app, tmp_path, monkeypatch):
    app, path, _ = held_app
    core = app.app.state.core
    edited = tmp_path / "config.toml"
    edited.write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(core, "config_path", edited)
    monkeypatch.setattr(app.app.state.spares, "run", lambda *_: pytest.fail("ran"))
    with TestClient(app, base_url=BASE, headers=AUTH) as client:
        response = client.get(path, params={"draft": "content/drafts/x.md"})
    assert response.status_code == 409
    assert response.json()["refusal"]["message"] == _executor.CONFIG_CHANGED


def test_a_client_that_leaves_has_its_slow_read_finished_and_dropped(held_app):
    app, path, gate = held_app
    spares = app.app.state.spares
    finished = threading.Event()
    run = spares.run

    def watched(fn, kwargs):
        try:
            return run(fn, kwargs)
        finally:
            finished.set()

    spares.run = watched

    async def body():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url=BASE, headers=AUTH) as client:
            left = asyncio.create_task(client.get(path, params={"draft": "content/drafts/x.md"}))
            await asyncio.sleep(0.2)
            left.cancel()
            with pytest.raises(asyncio.CancelledError):
                await left
            gate.write_text("go", encoding="utf-8")
            assert await asyncio.to_thread(finished.wait, WAIT)

    asyncio.run(body())


def test_an_answer_that_cannot_be_pickled_is_encoded_as_a_runtime_error():
    kind, (module, name, args, _) = pickle.loads(_spare_worker.encoded(("ok", threading.Lock())))
    assert (kind, module, name) == ("raised", "builtins", "RuntimeError")
    assert args[0].startswith("The call's answer could not be sent back to the webapp:")
