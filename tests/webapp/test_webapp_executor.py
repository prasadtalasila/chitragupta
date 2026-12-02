import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from chitragupta.webapp import _executor, paper
from chitragupta.webapp._app import build_app
from tests.webapp._papers import FACTORY, OVERVIEW, SYNC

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
    monkeypatch.setattr(paper, "paper_passages", recorder)

    async def body():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url=BASE, headers=AUTH) as client:
            first = asyncio.create_task(_get(client, OVERVIEW))
            await _started(recorder)
            second = asyncio.create_task(_get(client, SYNC))
            await asyncio.sleep(0.05)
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
    monkeypatch.setattr(paper, "paper_passages", recorder)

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
