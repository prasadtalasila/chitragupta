import asyncio
import dataclasses
import threading

import pytest

from chitragupta.core import config
from chitragupta.webapp import _executor
from chitragupta.webapp._routes import draft_writes
from tests.webapp.agent.agent_app import (
    kinds,
    make_agent,
    opened,
    prompt,
    served,
    steps,
    texts,
    turn_end,
)

WAIT = 10
DRAFT = "content/drafts/a.md"


class Waiting:
    def __init__(self):
        self.started = threading.Event()
        self.release = threading.Event()
        self.thread = None

    def __call__(self, *, write_scope=None, **arguments):
        self.thread = threading.current_thread().name
        self.started.set()
        assert self.release.wait(WAIT)
        return {"output": arguments["input_path"]}


@pytest.fixture
def waiting(monkeypatch):
    builder = Waiting()
    render = next(r for r in draft_writes.ROUTES if r.path == "/api/draft/render")
    route = dataclasses.replace(render, builder=builder)
    monkeypatch.setattr(draft_writes, "ROUTES", (route,))
    return builder


@pytest.fixture
def agent(tmp_path, app_dir, monkeypatch, waiting):
    root = tmp_path / "project"
    (root / "content" / "drafts").mkdir(parents=True)
    monkeypatch.setattr(config, "PROJECT_ROOT", root)
    monkeypatch.chdir(root)
    return make_agent(tmp_path, root, app_dir, monkeypatch)


def test_a_render_in_progress_does_not_stall_the_agents_stream_or_a_route_off_the_core(
    agent, waiting
):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            render = asyncio.create_task(
                client.post("/api/draft/render", json={"input_path": DRAFT})
            )
            assert await asyncio.to_thread(waiting.started.wait, WAIT)
            await prompt(client, steps({"text": "one two three", "chunks": 3, "delay": 0.05}))
            streamed = await stream.until(turn_end)
            status = await client.get("/api/status")
            still = render.done()
            waiting.release.set()
            return streamed, status, still, await render

    streamed, status, still, render = asyncio.run(body())
    assert texts(streamed) == "one two three"
    assert kinds(streamed).count("text") == 3
    assert status.status_code == 200
    assert still is False
    assert (render.status_code, render.json()) == (200, {"output": DRAFT})
    assert waiting.thread == f"{_executor.THREAD_NAME}_0"
