import asyncio
import dataclasses
import io
import os
import pickle
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from chitragupta.core import config, results, tex_engine
from chitragupta.core.draft.spec._read import SpecProblems
from chitragupta.core.policy.scope import READ
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.webapp import _executor, _jobs, _routes, _spare, _spare_worker
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import review_reads
from tests.webapp import _spare_builders as builders
from tests.webapp.agent.agent_app import eventually
from tests.substitutes import fresh_filing_gate
from tests.webapp.jobs import kit

PORT = 8123
TOKEN = "t" * 43
AUTH = {"Authorization": f"Bearer {TOKEN}"}
BASE = f"http://127.0.0.1:{PORT}"
WAIT = 60
WARM = ("tests.webapp._spare_builders",)
pytestmark = pytest.mark.real_spare


# An in-process `serve` closes the filing gate, which is one per process.
@pytest.fixture(autouse=True)
def gate_of_its_own(monkeypatch):
    fresh_filing_gate(monkeypatch)


class Kept(io.BytesIO):
    def close(self):
        self.shut = True


class Child:
    def __init__(self, out=b"", code=0):
        self.stdin, self.stdout, self.returncode = Kept(), Kept(out), code
        self.killed = self.waited = False

    @property
    def sent(self):
        return self.stdin.getvalue() or None

    def poll(self):
        return None if not self.killed else -9

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        self.waited = True
        self.timeouts = [*getattr(self, "timeouts", []), timeout]
        if getattr(self, "hangs", False) and timeout is not None:
            raise subprocess.TimeoutExpired("child", timeout)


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
    return _spare_worker.framed(("ok", value))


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


def test_a_slow_call_that_starts_a_program_answers(spares):
    asked = spares.submit("program", builders.program, {})
    assert asked.result(WAIT) == "ran"


def test_a_program_a_slow_call_starts_reads_no_input_of_the_lanes(spares):
    asked = spares.submit("reading", builders.program_reading_its_input, {})
    assert asked.result(WAIT / 2).strip() == "''"


def test_a_child_that_ends_without_an_answer_is_said_so(spares):
    with pytest.raises(_spare.Ended, match=r"exit code 3"):
        spares.run(builders.ended, {})


CUT = """
import os, pickle, sys
sys.stdin.buffer.read(1)
whole = pickle.dumps(("ok", "x" * 5000))
os.write(1, whole[: len(whole) // 2])
os._exit(9)
"""


def _cut(_warm, env):
    return subprocess.Popen(
        [sys.executable, "-c", CUT], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env
    )


def test_a_child_that_ends_part_way_through_its_answer_is_said_so():
    spares = _spare.Spares(WARM, spawn=_cut)
    try:
        with pytest.raises(_spare.Ended, match=r"exit code 9"):
            spares.run(builders.where, {})
    finally:
        spares.close()


def test_a_child_that_ended_before_its_request_is_said_so():
    spawner = Spawner((b"", 4))
    spares = _spare.Spares(WARM, spawn=spawner)

    def broken(_data):
        raise BrokenPipeError

    spares.prime()
    spawner.children[0][1].stdin.write = broken
    with pytest.raises(_spare.Ended, match=r"exit code 4"):
        spares.run(builders.where, {})
    spares.close()


def test_a_spare_whose_server_is_gone_ends_without_finishing(tmp_path):
    gate = tmp_path / "gate"
    child = _spare.start(WARM, _jobs.environment())
    try:
        child.stdin.write(_spare_worker.framed((builders.__name__, "held", {"gate": str(gate)})))
        child.stdin.flush()
        child.stdin.close()
        assert child.wait(timeout=WAIT) == _spare_worker.ORPHANED
        assert child.stdout.read() == b""
    finally:
        child.kill()
        child.wait()
        child.stdout.close()
    assert not gate.exists()


def test_a_spare_that_answered_exits_cleanly_while_its_server_still_holds_the_input():
    child = _spare.start(WARM, _jobs.environment())
    try:
        child.stdin.write(_spare_worker.framed((builders.__name__, "missing", {})))
        child.stdin.flush()
        kind, _ = _spare_worker.read_frame(child.stdout)
        assert child.wait(timeout=WAIT) == 0
    finally:
        child.kill()
        child.wait()
        child.stdin.close()
        child.stdout.close()
    assert kind == "raised"


def _piped(data, *, held=False):
    read, write = os.pipe()
    writer = os.fdopen(write, "wb")
    writer.write(data)
    writer.flush()
    if not held:
        writer.close()
    return os.fdopen(read, "rb"), writer


def test_serve_ends_the_child_when_its_input_closes_before_the_answer_is_taken(tmp_path):
    gate = tmp_path / "gate"
    left = []

    def leave(code):
        left.append(code)
        gate.write_text("go", encoding="utf-8")

    sent, _ = _piped(_spare_worker.framed((builders.__name__, "held", {"gate": str(gate)})))
    out = io.BytesIO()
    with sent:
        _spare_worker.serve((), sent, out, leave)
    assert set(left) == {_spare_worker.ORPHANED}
    assert out.getvalue() == b""


def test_an_orphan_whose_call_ends_while_its_programs_are_stopped_still_leaves_orphaned(
    tmp_path, monkeypatch
):
    gate = tmp_path / "gate"
    returned = threading.Event()
    left = []

    def stopping():
        gate.write_text("go", encoding="utf-8")
        returned.wait(WAIT)

    monkeypatch.setattr(_spare_worker, "_stop_started", stopping)
    sent, _ = _piped(_spare_worker.framed((builders.__name__, "held", {"gate": str(gate)})))
    out = io.BytesIO()
    with sent:
        _spare_worker.serve((), sent, out, left.append)
    seen = list(left)
    returned.set()
    assert seen == [_spare_worker.ORPHANED]
    assert out.getvalue() == b""


def _until(check, seconds=WAIT / 3):
    deadline = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < deadline
        time.sleep(0.02)


def test_serve_never_ends_a_child_that_answered_when_its_input_closes_after():
    left = threading.Event()
    reader, writer = _piped(_spare_worker.framed((builders.__name__, "missing", {})), held=True)
    with reader:
        with writer:
            out = io.BytesIO()
            _spare_worker.serve((), reader, out, lambda _code: left.set())
            (watcher,) = [t for t in threading.enumerate() if t.name == _spare_worker.WATCHER]
        watcher.join(WAIT)
    assert not watcher.is_alive()
    assert not left.is_set()
    assert _spare_worker.read_frame(io.BytesIO(out.getvalue()))[0] == "raised"


def test_a_spare_that_answered_exits_by_the_normal_path_when_its_input_closes_at_once(tmp_path):
    gate = tmp_path / "gate"
    child = _spare.start(WARM, _jobs.environment())
    try:
        child.stdin.write(
            _spare_worker.framed((builders.__name__, "lingering", {"gate": str(gate)}))
        )
        child.stdin.flush()
        kind, _ = _spare_worker.read_frame(child.stdout)
        child.stdin.close()
        _until(Path(f"{gate}.eof").exists)
        gate.write_text("go", encoding="utf-8")
        assert child.wait(timeout=WAIT) == 0
    finally:
        child.kill()
        child.wait()
        child.stdout.close()
    assert kind == "ok"


def test_a_spare_is_started_ahead_and_replaced_as_each_read_takes_one():
    spawner = Spawner((_answer(1),), (_answer(2),))
    spares = _spare.Spares(WARM, spawn=spawner, workers=1)
    spares.prime()
    spares.prime()
    assert len(spawner.children) == 1
    assert spares.run(builders.where, {"k": 1}) == 1
    assert len(spawner.children) == 2
    first = spawner.children[0][1]
    assert _spare_worker.read_frame(io.BytesIO(first.sent)) == (
        builders.where.__module__,
        "where",
        {"k": 1},
    )
    assert first.stdin.shut and first.stdout.shut and first.waited
    assert spares.run(builders.where, {}) == 2
    assert [warm for warm, _ in spawner.children] == [WARM] * 3
    spares.close()
    assert spawner.children[2][1].stdin.shut and spawner.children[2][1].waited
    assert not spawner.children[0][1].killed


def test_a_read_with_no_spare_ready_starts_one_and_leaves_another():
    spawner = Spawner((_answer("x"),))
    spares = _spare.Spares(WARM, spawn=spawner, workers=1)
    assert spares.run(builders.where, {}) == "x"
    assert len(spawner.children) == 2
    spares.close()


def test_a_spare_that_died_while_waiting_is_replaced_not_used():
    spawner = Spawner((b"",), (_answer("fresh"),))
    spares = _spare.Spares(WARM, spawn=spawner, workers=1)
    spares.prime()
    spawner.children[0][1].kill()
    assert spares.run(builders.where, {}) == "fresh"
    assert spawner.children[0][1].sent is None
    spares.close()


def test_a_spare_started_under_another_environment_is_ended_not_used(monkeypatch):
    spawner = Spawner((b"",), (_answer("fresh"),))
    spares = _spare.Spares(WARM, spawn=spawner, workers=1)
    spares.prime()
    monkeypatch.setenv("PATH", "/nowhere")
    assert spares.run(builders.where, {}) == "fresh"
    stale = spawner.children[0][1]
    assert stale.sent is None and stale.killed and stale.waited
    assert spawner.envs[1]["PATH"] == "/nowhere" != spawner.envs[0]["PATH"]
    spares.close()


def test_a_closed_lane_starts_nothing_and_refuses_a_read():
    spawner = Spawner()
    spares = _spare.Spares(WARM, spawn=spawner, workers=1)
    spares.close()
    spares.prime()
    with pytest.raises(Conflict, match="stopping"):
        spares.run(builders.where, {})
    assert spawner.children == []


def test_as_many_spares_as_workers_are_started_ahead():
    spawner = Spawner((_answer(1),))
    spares = _spare.Spares(WARM, spawn=spawner, workers=3)
    spares.prime()
    spares.prime()
    assert len(spawner.children) == 3
    assert spares.run(builders.where, {}) == 1
    assert len(spawner.children) == 4
    spares.close()


def test_ready_spares_that_died_are_all_replaced_not_used():
    spawner = Spawner((b"",), (b"",), (_answer("third"),))
    spares = _spare.Spares(WARM, spawn=spawner, workers=3)
    spares.prime()
    dead = [child for _, child in spawner.children[:2]]
    for child in dead:
        child.kill()
    assert spares.run(builders.where, {}) == "third"
    assert all(child.sent is None and child.waited for child in dead)
    assert len(spares._ready) == 3
    spares.close()


def test_close_leaves_no_ready_spare_running():
    spawner = Spawner()
    spares = _spare.Spares(WARM, spawn=spawner, workers=3)
    spares.prime()
    spares.close()
    assert all(child.stdin.shut and child.waited for _, child in spawner.children)
    assert spares._ready == []


def test_close_asks_each_child_to_end_and_kills_none_that_does():
    spares = _spare.Spares(WARM, spawn=Spawner())
    running = Child()
    spares._running.add(running)
    spares.close()
    assert running.stdin.shut and running.waited
    assert not running.killed


def test_close_gives_every_child_one_shared_bound_then_kills_those_left(monkeypatch):
    spares = _spare.Spares(WARM, spawn=Spawner())
    hung = [Child(), Child(), Child()]
    for child in hung:
        child.hangs = True
        spares._running.add(child)
    clock = iter([100.0, 102.0, 104.0, 106.0])
    monkeypatch.setattr(_spare.time, "monotonic", lambda: next(clock))
    spares.close()
    bounds = sorted(child.timeouts[0] for child in hung)
    assert bounds == [0.0, _spare.GRACE - 4.0, _spare.GRACE - 2.0]
    assert all(child.killed and child.timeouts[1] is None for child in hung)


def _grandchild(pidfile, child=None):
    def started():
        assert child is None or child.poll() is None, child.stdout.read()
        return pidfile.exists()

    _until(started, WAIT)
    return int(pidfile.read_text(encoding="utf-8"))


def _reaped(pid):
    try:
        _until(lambda: not kit.alive(pid), WAIT)
    finally:
        if kit.alive(pid):
            os.kill(pid, 9)


def test_a_spare_whose_server_is_gone_ends_the_render_it_started(tmp_path):
    pidfile = tmp_path / "grandchild"
    child = _spare.start(WARM, _jobs.environment())
    request = (builders.__name__, "rendering", {"pidfile": str(pidfile)})
    child.stdin.write(_spare_worker.framed(request))
    child.stdin.flush()
    grandchild = _grandchild(pidfile, child)
    try:
        child.stdin.close()
        assert child.wait(timeout=WAIT) == _spare_worker.ORPHANED
    finally:
        child.kill()
        child.wait()
        child.stdout.close()
        _reaped(grandchild)


def test_close_ends_a_running_call_and_the_render_it_started_without_a_kill(tmp_path):
    pidfile = tmp_path / "grandchild"
    spares = _spare.Spares(WARM)
    asked = spares.submit("render", builders.rendering, {"pidfile": str(pidfile)})
    grandchild = _grandchild(pidfile)
    (running,) = spares._running
    try:
        spares.close()
        assert running.returncode == _spare_worker.ORPHANED
        with pytest.raises(_spare.Ended):
            asked.result(WAIT)
    finally:
        _reaped(grandchild)


def test_a_raised_answer_is_rebuilt_by_class_arguments_and_fields():
    spawner = Spawner((_spare_worker.framed(_spare_worker.raised(SpecProblems(["a"], "b"))),))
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


def test_the_warmed_modules_are_the_pooled_routes_builders_modules():
    assert _spare.modules_of([builders.where, builders.missing, dataclasses.replace]) == (
        "dataclasses",
        "tests.webapp._spare_builders",
    )
    assert _routes.spare_modules() == (
        "chitragupta.core.draft.authorship._record",
        "chitragupta.core.draft.dossier.archive.backups",
        "chitragupta.core.draft.render",
        "chitragupta.core.draft.style.live",
        "chitragupta.core.draft.style.spelling.actions",
        "chitragupta.core.review.agenda",
        "chitragupta.core.review.authorship",
        "chitragupta.core.review.citation_coverage",
        "chitragupta.core.review.citation_provenance",
        "chitragupta.core.review.citekey_union",
        "chitragupta.core.review.claim_support",
        "chitragupta.core.review.figure_layout",
        "chitragupta.core.review.quotation",
        "chitragupta.core.review.reader",
        "chitragupta.core.review.synthesis",
        "chitragupta.core.review.uncited_prose",
        "chitragupta.core.review.verbatim_cards",
        "chitragupta.core.review.verbatim_check._scan_cmd",
        "chitragupta.core.review.verbatim_digest",
        "chitragupta.webapp._routes.declare_authored",
        "chitragupta.webapp._routes.project_authored",
        "chitragupta.webapp._routes.reader_known",
    )


def test_serve_imports_the_warm_modules_then_answers_one_call(monkeypatch):
    monkeypatch.delitem(sys.modules, "tests.webapp._spare_builders")
    sent, held = _piped(_spare_worker.framed((builders.__name__, "missing", {})), held=True)
    out = io.BytesIO()
    with sent, held:
        _spare_worker.serve(WARM, sent, out, lambda _code: None)
    assert "tests.webapp._spare_builders" in sys.modules
    kind, (module, name, args, state) = _spare_worker.read_frame(io.BytesIO(out.getvalue()))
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


def test_main_keeps_fd_1_for_the_answer_and_fd_0_for_the_request_on_copies(monkeypatch):
    seen = []
    files = {9: io.BytesIO(), 8: io.BytesIO()}
    for fd, made in files.items():
        made.close = lambda fd=fd: seen.append(("closed", fd))
    monkeypatch.setattr(os, "dup", lambda fd: seen.append(("dup", fd)) or {1: 9, 0: 8}[fd])
    monkeypatch.setattr(
        os, "fdopen", lambda fd, mode, **kw: seen.append(("fdopen", fd, mode, kw)) or files[fd]
    )
    monkeypatch.setattr(os, "open", lambda path, flags: seen.append(("open", path)) or 7)
    monkeypatch.setattr(os, "dup2", lambda fd, to: seen.append(("dup2", fd, to)))
    monkeypatch.setattr(os, "close", lambda fd: seen.append(("close", fd)))
    monkeypatch.setattr(
        _spare_worker, "serve", lambda warm, reader, writer: seen.append((warm, reader, writer))
    )
    stdout = sys.stdout
    _spare_worker.main(["m"])
    assert sys.stdout is sys.stderr
    sys.stdout = stdout
    assert seen == [
        ("dup", 1),
        ("fdopen", 9, "wb", {}),
        ("dup2", 2, 1),
        ("dup", 0),
        ("fdopen", 8, "rb", {"closefd": False}),
        ("open", os.devnull),
        ("dup2", 7, 0),
        ("close", 7),
        (["m"], files[8], files[9]),
        ("closed", 9),
    ]


def _slow_app(app_dir, sessions, monkeypatch, builder, arguments):
    monkeypatch.setitem(results.REGISTRY, "review support", [builder])
    slow = dataclasses.replace(
        next(route for route in review_reads.ROUTES if route.path == "/api/review/support"),
        builder=builder,
        arguments=lambda _query: arguments,
    )
    monkeypatch.setattr(review_reads, "ROUTES", (slow,))
    return build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions), slow.path


@pytest.fixture
def held_app(app_dir, sessions, monkeypatch, tmp_path):
    gate = tmp_path / "gate"
    built, path = _slow_app(app_dir, sessions, monkeypatch, builders.held, {"gate": str(gate)})
    yield built, path, gate
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


def test_a_slow_read_whose_child_ends_without_an_answer_is_a_409_saying_so(
    app_dir, sessions, monkeypatch
):
    app, path = _slow_app(app_dir, sessions, monkeypatch, builders.ended, {})
    with TestClient(app, base_url=BASE, headers=AUTH) as client:
        response = client.get(path, params={"draft": "content/drafts/x.md"})
    assert response.status_code == 409
    assert response.json()["refusal"]["message"] == _spare.ENDED.format(code=3)


def test_a_core_call_answers_while_a_slow_read_runs(held_app):
    app, path, gate = held_app
    core = app.app.state.core

    async def body():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url=BASE, headers=AUTH) as client:
            slow = asyncio.create_task(client.get(path, params={"draft": "content/drafts/x.md"}))
            await eventually(lambda: app.app.state.spares._running)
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
        ready = [child for child, _ in spares._ready]
        assert ready and all(child.poll() is None for child in ready)
    assert all(child.wait(WAIT) is not None for child in ready)
    assert spares._ready == []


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
        answer = run(fn, kwargs)
        finished.set()
        return answer

    spares.run = watched

    async def body():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url=BASE, headers=AUTH) as client:
            left = asyncio.create_task(client.get(path, params={"draft": "content/drafts/x.md"}))
            await eventually(lambda: spares._running)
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


def test_an_orphan_that_never_loaded_the_tex_engine_stops_nothing(monkeypatch):
    stopped = []
    monkeypatch.setattr(tex_engine, "stop_running", lambda: stopped.append(True))
    monkeypatch.delitem(sys.modules, tex_engine.__name__)
    _spare_worker._stop_started()
    assert stopped == []


def test_an_interrupted_spare_worker_exits_without_a_traceback(monkeypatch):
    def interrupted(*_args):
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "dup", lambda _fd: 9)
    monkeypatch.setattr(os, "fdopen", lambda _fd, _mode, **_options: io.BytesIO())
    monkeypatch.setattr(os, "dup2", lambda _fd, _to: None)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"")))
    monkeypatch.setattr(sys, "stdout", sys.stdout)
    monkeypatch.setattr(_spare_worker, "serve", interrupted)
    with pytest.raises(SystemExit) as ended:
        _spare_worker.main(["m"])
    assert ended.value.code == 130


def test_a_file_problem_leaves_the_worker_already_explained(tmp_path):
    draft = tmp_path / "draft.md"
    draft.write_bytes(b"\xff")
    kind, (module, name, args, _) = _spare_worker.answer_of(
        builders.__name__, "read", {"path": str(draft)}
    )
    assert (kind, module, name) == ("raised", "chitragupta.core.refusals", "EnvironmentRefused")
    assert args[0].startswith(f"{draft} is not UTF-8 text")
