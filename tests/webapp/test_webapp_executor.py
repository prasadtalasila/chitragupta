import asyncio
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from chitragupta.core import config
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor, paper
from chitragupta.webapp._app import build_app
from tests.webapp._papers import FACTORY, OVERVIEW, SYNC
from tests.webapp.agent.agent_app import eventually

PORT = 8123
TOKEN = "t" * 43
AUTH = {"Authorization": f"Bearer {TOKEN}"}
BASE = f"http://127.0.0.1:{PORT}"
WAIT = 10


@pytest.fixture
def app(app_dir, sessions):
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    built.app.state.core.shutdown(wait=True)


class Recorder:
    def __init__(self):
        self.calls = []
        self.first_started = threading.Event()
        self.release = threading.Event()

    def __call__(self, citekey):
        self.calls.append(("start", citekey, threading.current_thread().name))
        if citekey == OVERVIEW:
            self.first_started.set()
            assert self.release.wait(WAIT)
        self.calls.append(("end", citekey, threading.current_thread().name))
        return {"citekey": citekey}


def _get(client, citekey):
    return client.get("/api/paper", params={"citekey": citekey})


async def _started(recorder):
    assert await asyncio.to_thread(recorder.first_started.wait, WAIT)


def test_the_core_executor_is_one_named_thread(app):
    core = app.app.state.core
    assert isinstance(core, ThreadPoolExecutor)
    assert core._max_workers == 1
    assert core._thread_name_prefix == _executor.THREAD_NAME == "chitragupta-core"


def test_two_requests_run_on_one_core_thread_in_arrival_order(app, monkeypatch):
    recorder = Recorder()
    monkeypatch.setattr(paper, "build_paper", recorder)

    async def body():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url=BASE, headers=AUTH) as client:
            first = asyncio.create_task(_get(client, OVERVIEW))
            await _started(recorder)
            second = asyncio.create_task(_get(client, SYNC))
            await eventually(lambda: app.app.state.core._work_queue.qsize() == 1)
            recorder.release.set()
            return await first, await second

    first, second = asyncio.run(body())
    assert (first.json(), second.json()) == ({"citekey": OVERVIEW}, {"citekey": SYNC})
    assert [(step, key) for step, key, _ in recorder.calls] == [
        ("start", OVERVIEW),
        ("end", OVERVIEW),
        ("start", SYNC),
        ("end", SYNC),
    ]
    names = {name for _, _, name in recorder.calls}
    assert len(names) == 1
    assert names.pop().startswith("chitragupta-core")
    assert threading.current_thread().name not in names


def test_a_client_that_leaves_mid_call_has_its_call_finished_and_dropped(app, monkeypatch):
    recorder = Recorder()
    monkeypatch.setattr(paper, "build_paper", recorder)

    async def body():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url=BASE, headers=AUTH) as client:
            left = asyncio.create_task(_get(client, OVERVIEW))
            await _started(recorder)
            left.cancel()
            with pytest.raises(asyncio.CancelledError):
                await left
            recorder.release.set()
            return await _get(client, FACTORY)

    following = asyncio.run(body())
    assert following.status_code == 200
    assert following.json() == {"citekey": FACTORY}
    assert [(step, key) for step, key, _ in recorder.calls] == [
        ("start", OVERVIEW),
        ("end", OVERVIEW),
        ("start", FACTORY),
        ("end", FACTORY),
    ]


def test_the_executor_is_shut_down_when_the_lifespan_ends(app):
    with TestClient(app, base_url=BASE) as client:
        assert client.get("/api/status", headers=AUTH).status_code == 200
        app.app.state.core.submit(lambda: None).result(WAIT)
    with pytest.raises(RuntimeError, match="shutdown"):
        app.app.state.core.submit(lambda: None)


@pytest.fixture
def config_file(tmp_path, monkeypatch):
    path = tmp_path / "config.toml"
    path.write_text("[bib]\npath = 'papers/bibliography.bib'\n", encoding="utf-8")
    monkeypatch.setattr(config, "CONFIG_PATH", path)
    return path


def _later(path):
    info = path.stat()
    os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 10**9))


def test_a_changed_config_file_answers_409_and_runs_nothing(config_file, app, monkeypatch):
    monkeypatch.setattr(paper, "build_paper", lambda key: pytest.fail(key))
    config_file.write_text("[bib]\npath = 'elsewhere.bib'\n", encoding="utf-8")
    _later(config_file)
    with TestClient(app, base_url=BASE, headers=AUTH) as client:
        response = _get(client, OVERVIEW)
    assert response.status_code == 409
    assert response.json() == {
        "refusal": {"reason": "conflict", "message": _executor.CONFIG_CHANGED, "exit_code": 1}
    }
    assert "Restart `chitragupta webapp`" in _executor.CONFIG_CHANGED


def test_submit_refuses_a_changed_config_file_too(config_file, app):
    config_file.write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(Conflict, match="config.toml changed"):
        asyncio.run(_executor.submit(app.app.state.core, lambda: pytest.fail("ran")))


def test_the_same_bytes_written_again_change_nothing(config_file, app):
    config_file.write_bytes(config_file.read_bytes())
    _later(config_file)
    assert asyncio.run(_executor.submit(app.app.state.core, lambda: 7)) == 7


def test_the_same_bytes_under_a_new_mtime_are_hashed_once(config_file, app, monkeypatch):
    core = app.app.state.core
    config_file.write_bytes(config_file.read_bytes())
    _later(config_file)
    asyncio.run(_executor.submit(core, lambda: 7))
    assert core.config_stamp.mtime_ns == config_file.stat().st_mtime_ns
    monkeypatch.setattr(_executor, "_digest", lambda path: pytest.fail("hashed again"))
    assert asyncio.run(_executor.submit(core, lambda: 8)) == 8


@pytest.mark.parametrize(
    "before, after, changed",
    [(True, True, False), (True, False, True), (False, False, False), (False, True, True)],
)
def test_a_config_file_that_comes_or_goes_is_a_change(tmp_path, before, after, changed):
    path = tmp_path / "config.toml"
    if before:
        path.write_text("x = 1\n", encoding="utf-8")
    taken = _executor.stamp(path)
    if not after:
        path.unlink(missing_ok=True)
    elif not before:
        path.write_text("x = 1\n", encoding="utf-8")
    assert _executor.recheck(taken, path)[0] is changed


def test_a_config_path_that_cannot_be_read_has_no_stamp(tmp_path):
    assert _executor.stamp(tmp_path) is None
    assert _executor.recheck(None, tmp_path) == (False, None)


def test_begin_hands_back_the_core_calls_own_future_unshielded(app):
    async def body():
        future = _executor.begin(app.app.state.core, threading.current_thread)
        ended = asyncio.Event()
        future.add_done_callback(lambda _: ended.set())
        await ended.wait()
        return future.result().name

    assert asyncio.run(body()) == f"{_executor.THREAD_NAME}_0"


def test_begin_refuses_a_changed_config_file_before_any_call(config_file, app):
    config_file.write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(Conflict, match="config.toml changed"):
        _executor.begin(app.app.state.core, lambda: pytest.fail("ran"))
