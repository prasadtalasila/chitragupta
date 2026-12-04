import asyncio
import dataclasses
import threading
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.webapp import _executor
from chitragupta.webapp._routes import draft_writes
from tests.webapp.agent.agent_app import (
    answer,
    bash,
    kinds,
    make_agent,
    opened,
    prompt,
    served,
    steps,
    texts,
    turn_end,
)
from tests.webapp.agent.bound_app import OTHER, PASSING, bound_agent, choose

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


RENDER = "python -m chitragupta.draft render {} --format md"
RENDERED = Path("content/rendered/twin-basics/ch-staleness.md")


@pytest.fixture
def bound(isolated_config, tmp_path, app_dir, monkeypatch):
    return bound_agent(tmp_path, app_dir, monkeypatch)


def test_a_render_under_read_asks_a_card_and_writes_nothing_before_the_answer(bound):
    (bound.root / RENDERED).unlink(missing_ok=True)

    async def body():
        async with served(bound) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(bash(RENDER.format(PASSING), run=1)))
            asked = await stream.kind("approval")
            before = (bound.root / RENDERED).exists()
            await answer(client, asked["request"], "deny")
            await stream.until(turn_end)
        return asked, before

    asked, before = asyncio.run(body())
    assert asked["reason"] == "first_write" and asked["bind"] == PASSING
    assert before is False and not (bound.root / RENDERED).exists()


def test_a_render_of_the_bound_draft_runs_with_no_card_and_writes_its_output(bound):
    (bound.root / RENDERED).unlink(missing_ok=True)

    async def body():
        async with served(bound) as client, opened(client) as stream:
            await stream.next()
            await choose(client, PASSING)
            await stream.kind("gate")
            await prompt(client, steps(bash(RENDER.format(PASSING), run=1)))
            return await stream.until(turn_end)

    events = asyncio.run(body())
    assert "approval" not in kinds(events)
    assert (bound.root / RENDERED).is_file()


def test_a_render_of_another_draft_under_a_draft_scope_asks_to_bind_it(bound):
    async def body():
        async with served(bound) as client, opened(client) as stream:
            await stream.next()
            await choose(client, PASSING)
            await stream.kind("gate")
            await prompt(client, steps(bash(RENDER.format(OTHER), run=1)))
            asked = await stream.kind("approval")
            await answer(client, asked["request"], "deny")
            await stream.until(turn_end)
        return asked

    asked = asyncio.run(body())
    assert (asked["reason"], asked["bind"]) == ("other_draft", OTHER)
