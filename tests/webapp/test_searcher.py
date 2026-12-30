import asyncio
import os
import subprocess
import sys
import threading
import time
import types

import pytest

from chitragupta.core import config
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.webapp import _executor, _jobs, _searcher, _spare
from chitragupta.webapp._searcher import DIED, SLOW, Searcher
from tests.conftest import REPO_ROOT
from tests.webapp.agent.agent_app import eventually

FAKE = """
import os, sys, time
from chitragupta.webapp._spare_worker import framed, raised, read_frame
from chitragupta.core.refusals import NotFound
while (kwargs := read_frame(sys.stdin.buffer)) is not None:
    if kwargs["query"] == "die":
        os._exit(3)
    time.sleep(kwargs.get("wait", 0))
    while "gate" in kwargs and not os.path.exists(kwargs["gate"]):
        time.sleep(0.01)
    if kwargs["query"] == "refuse":
        answer = raised(NotFound("no index", exit_code=4))
    else:
        answer = ("ok", {"pid": os.getpid(), "query": kwargs["query"], "at": time.monotonic()})
    sys.stdout.buffer.write(framed(answer))
    sys.stdout.buffer.flush()
"""
WAIT = 20


class Spawner:
    def __init__(self):
        self.children = []

    def __call__(self, env):
        path = os.pathsep.join(filter(None, [env.get("PYTHONPATH"), str(REPO_ROOT)]))
        env = {**env, "PYTHONPATH": path}
        child = subprocess.Popen(
            [sys.executable, "-c", FAKE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env
        )
        self.children.append(child)
        return child


class Asked:
    def __init__(self, core):
        self.app = types.SimpleNamespace(state=types.SimpleNamespace(core=core))
        self.left = asyncio.Event()

    async def receive(self):
        await self.left.wait()
        return {"type": "http.disconnect"}


@pytest.fixture
def core(isolated_config):
    made = _executor.new()
    yield made
    made.shutdown()


@pytest.fixture
def searcher(core):
    made = []

    def make(**options):
        made.append(Searcher(spawn=Spawner(), **options))
        return made[-1]

    yield make
    for each in made:
        each.close()


def ask(searcher, core, *queries):
    async def every():
        return [await searcher.run(Asked(core), {"query": query}) for query in queries]

    return asyncio.run(asyncio.wait_for(every(), WAIT))


def ended(child):
    deadline = time.monotonic() + WAIT
    while child.poll() is None:
        assert time.monotonic() < deadline, "the child is still running"
        time.sleep(0.01)
    return True


def waiting(searcher):
    return searcher._busy and searcher._lane._work_queue.qsize() == 1


def children(searcher):
    return searcher._spawn.children


def let_go(searcher, child):
    return ended(child) and child.stdin.closed and child.stdout.closed and searcher._resting is None


def test_two_runs_use_one_child(searcher, core):
    made = searcher()
    one, two = ask(made, core, "a", "b")
    assert (one["query"], two["query"]) == ("a", "b")
    assert one["pid"] == two["pid"]
    assert len(children(made)) == 1


def test_one_runs_at_a_time_and_the_rest_wait_in_order(searcher, core):
    made = searcher()

    async def together():
        asked = [
            asyncio.ensure_future(made.run(Asked(core), {"query": name, "wait": 0.05}))
            for name in "abc"
        ]
        return await asyncio.gather(*asked)

    found = asyncio.run(together())
    assert [each["query"] for each in sorted(found, key=lambda each: each["at"])] == list("abc")
    assert len({each["pid"] for each in found}) == 1


def test_a_waiting_run_whose_client_left_is_dropped(searcher, core, tmp_path):
    made, gate = searcher(), tmp_path / "go"

    async def one_leaves():
        first = asyncio.ensure_future(made.run(Asked(core), {"query": "a", "gate": str(gate)}))
        gone = Asked(core)
        second = asyncio.ensure_future(made.run(gone, {"query": "die"}))
        await eventually(lambda: waiting(made))
        gone.left.set()
        with pytest.raises(Conflict, match="left before"):
            await second
        gate.touch()
        found = await first
        return found, await made.run(Asked(core), {"query": "c"})

    first, last = asyncio.run(one_leaves())
    assert first["pid"] == last["pid"]


def test_an_idle_child_ends_and_the_next_run_starts_another(searcher, core):
    made = searcher(idle=0.05)
    ask(made, core, "a")
    assert ended(children(made)[0])
    ask(made, core, "b")
    assert len(children(made)) == 2


def test_a_run_in_progress_is_not_idle(searcher, core):
    made = searcher(idle=0.05)

    async def slow():
        return await made.run(Asked(core), {"query": "a", "wait": 0.3})

    assert asyncio.run(slow())["query"] == "a"


def test_a_late_idle_timer_leaves_a_busy_child_alone(searcher, core, tmp_path):
    made, gate = searcher(), tmp_path / "go"

    async def late():
        running = asyncio.ensure_future(made.run(Asked(core), {"query": "a", "gate": str(gate)}))
        await eventually(lambda: made._busy)
        made._idled()
        gate.touch()
        return await running

    assert asyncio.run(late())["query"] == "a"


def test_a_changed_environment_starts_another_child(searcher, core, monkeypatch):
    made = searcher()
    ask(made, core, "a")
    monkeypatch.setenv("CHITRAGUPTA_TEST_MARK", "1")
    ask(made, core, "b")
    first, second = children(made)
    assert ended(first) and second.poll() is None


def test_release_ends_the_child_and_the_next_run_starts_one(searcher, core):
    made = searcher()
    made.release()
    ask(made, core, "a")
    made.release()
    assert ended(children(made)[0])
    assert ask(made, core, "b")[0]["query"] == "b"


def test_close_ends_the_child_and_refuses_later_runs(searcher, core):
    made = searcher()
    ask(made, core, "a")
    made.close()
    assert ended(children(made)[0])
    with pytest.raises(Conflict, match="stopping"):
        ask(made, core, "b")


def test_close_ends_a_run_and_starts_no_waiting_one(searcher, core):
    made = searcher()

    async def closed():
        running = asyncio.ensure_future(made.run(Asked(core), {"query": "a", "wait": 30}))
        queued = asyncio.ensure_future(made.run(Asked(core), {"query": "b"}))
        await eventually(lambda: waiting(made))
        made.close()
        return await asyncio.gather(running, queued, return_exceptions=True)

    found = asyncio.run(asyncio.wait_for(closed(), WAIT))
    assert str(found[0]) == DIED
    assert isinstance(found[1], (Conflict, asyncio.CancelledError))
    assert len(children(made)) == 1


def test_a_child_that_dies_is_said_so_and_replaced(searcher, core):
    made = searcher()
    with pytest.raises(Conflict) as died:
        ask(made, core, "die")
    assert str(died.value) == DIED
    assert ask(made, core, "b")[0]["query"] == "b"
    assert len(children(made)) == 2


def test_a_child_that_hung_up_but_still_runs_is_ended_and_replaced(searcher, core, monkeypatch):
    made = searcher()

    async def hung_up():
        return await made.run(Asked(core), {"query": "a", "wait": 60})

    with monkeypatch.context() as patch:
        # A child cannot close the pipe itself on Windows: a venv's launcher holds it open too.
        patch.setattr(_searcher, "read_frame", lambda reader: None)
        with pytest.raises(Conflict) as died:
            asyncio.run(asyncio.wait_for(hung_up(), WAIT))
    assert str(died.value) == DIED
    assert let_go(made, children(made)[0])
    assert ask(made, core, "b")[0]["query"] == "b"
    assert len(children(made)) == 2


@pytest.mark.parametrize("stop", ["release", "close"])
def test_a_child_ended_during_its_run_is_ended_once(searcher, core, stop):
    made = searcher()
    kills = []

    async def stopped():
        running = asyncio.ensure_future(made.run(Asked(core), {"query": "a", "wait": 30}))
        await eventually(lambda: children(made))
        (child,) = children(made)
        kill = child.kill
        child.kill = lambda: (kills.append(child), kill())
        getattr(made, stop)()
        with pytest.raises(Conflict, match="stopped before it answered"):
            await running
        return child

    child = asyncio.run(asyncio.wait_for(stopped(), WAIT))
    assert kills == [child]
    assert let_go(made, child)


def test_a_child_that_died_while_idle_is_replaced_unseen(searcher, core):
    made = searcher()
    ask(made, core, "a")
    children(made)[0].kill()
    assert ended(children(made)[0])
    assert ask(made, core, "b")[0]["query"] == "b"


def test_a_child_that_takes_too_long_is_stopped_and_replaced(searcher, core):
    made = searcher(timeout=0.5)

    async def hangs():
        return await made.run(Asked(core), {"query": "a", "wait": 30})

    with pytest.raises(Conflict) as slow:
        asyncio.run(asyncio.wait_for(hangs(), WAIT))
    assert str(slow.value) == SLOW
    assert let_go(made, children(made)[0])
    made._timeout = WAIT
    assert ask(made, core, "b")[0]["query"] == "b"


def test_a_refusal_in_the_child_reaches_the_route_as_itself(searcher, core):
    made = searcher()
    with pytest.raises(NotFound, match="no index") as refused:
        ask(made, core, "refuse")
    assert refused.value.exit_code == 4
    assert ask(made, core, "b")[0]["query"] == "b"
    assert len(children(made)) == 1


def test_a_changed_config_is_refused_and_starts_nothing(searcher, core):
    made = searcher()
    core.config_path = config.CONTENT_DIR.parent / "config.toml"
    core.config_path.write_text("changed = 1", encoding="utf-8")
    core.config_stamp = None
    with pytest.raises(Conflict, match="config.toml changed"):
        ask(made, core, "a")
    assert children(made) == []


def test_the_real_child_is_started_on_the_worker(monkeypatch):
    started = []
    monkeypatch.setattr(
        subprocess, "Popen", lambda argv, **options: started.append((argv, options))
    )
    _searcher.start({"A": "1"})
    ((argv, options),) = started
    assert argv == [sys.executable, "-P", "-c", _searcher.WORKER]
    assert (options["stdin"], options["stdout"]) == (subprocess.PIPE, subprocess.PIPE)
    assert options["env"] == {"A": "1"}


def test_the_threads_end_with_the_searcher(core):
    made = Searcher(spawn=Spawner(), idle=60)
    ask(made, core, "a")
    made.close()
    deadline = time.monotonic() + WAIT
    while any(t.name.startswith(_searcher.THREAD_NAME) for t in threading.enumerate()):
        assert time.monotonic() < deadline
        time.sleep(0.01)


def test_the_stopping_words_are_the_slow_lanes():
    assert "stopping" in _spare.STOPPED and "CHITRAGUPTA_PROJECT" in _jobs.environment()


def test_a_broken_pipe_is_a_child_that_died(core):
    class Broken:
        returncode = None

        def __init__(self):
            self.stdin = self.stdout = self

        def write(self, _data):
            raise BrokenPipeError

        def close(self):
            raise BrokenPipeError

        def poll(self):
            return None

        kill = wait = poll

    made = Searcher(spawn=lambda _env: Broken())
    with pytest.raises(Conflict) as died:
        ask(made, core, "a")
    assert str(died.value) == DIED
    made.close()


def test_a_search_that_was_queued_when_the_server_stopped_starts_no_child(searcher):
    made = searcher()
    made.close()
    with pytest.raises(Conflict, match="stopping"):
        made._serve({"query": "a"})
    assert children(made) == []
