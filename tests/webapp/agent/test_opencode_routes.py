import asyncio
import json

import pytest

from chitragupta.core import webapp_runtime
from chitragupta.webapp.agent import opencode
from tests.webapp.agent.agent_app import (
    TAB,
    answer,
    eventually,
    expire,
    kinds,
    make_agent,
    opened,
    prompt,
    loop_idle,
    served,
    steps,
    turn_end,
)


@pytest.fixture
def root(sample_root):
    return sample_root


@pytest.fixture
def agent(tmp_path, root, app_dir, monkeypatch):
    return make_agent(tmp_path, root, app_dir, monkeypatch, harness="opencode")


def _tree(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for top in ("content", "papers")
        for path in sorted((root / top).rglob("*"))
        if path.is_file()
    }


def _replies(agent):
    path = agent.state / "replies.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return [json.loads(line)["body"]["reply"] for line in lines]


def _write(root, relative):
    return {"tool": "write", "input": {"filePath": str(root / relative), "content": "x\n"}}


def _bash(line):
    return {"tool": "bash", "input": {"command": line, "description": "d"}}


async def _ready(stream):
    first = await stream.next()
    assert (first["state"], first["note"]) == ("starting", opencode.NOTE)
    return await stream.next()


def test_nothing_under_content_or_papers_is_written_without_an_allow(agent, root):
    before = _tree(root)
    planted = webapp_runtime.folder(root) / "planted.md"
    calls = [
        _write(root, planted),
        _bash("cat ~/.codex/auth.json"),
        _write(root, "opencode.json"),
        _write(root, "content/drafts/new-chapter.md"),
        _bash("touch content/drafts/new-chapter.md"),
        {"text": "nothing written"},
    ]

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await _ready(stream)
            await prompt(client, steps(*calls))
            found = []
            while not found or found[-1]["kind"] != "turn_end":
                found.append(await stream.next())
                if found[-1]["kind"] == "approval":
                    await answer(client, found[-1]["request"], "deny")
        return found

    found = asyncio.run(asyncio.wait_for(body(), 60))
    refusals = [e for e in found if e["kind"] == "refusal"]
    assert [(r["by"], r["subject"]) for r in refusals] == [
        ("policy", str(planted)),
        ("policy", "cat ~/.codex/auth.json"),
        ("policy", "opencode.json"),
        ("person", "content/drafts/new-chapter.md"),
        ("person", "touch content/drafts/new-chapter.md"),
    ]
    assert [e["subject"] for e in found if e["kind"] == "approval"] == [
        "content/drafts/new-chapter.md",
        "touch content/drafts/new-chapter.md",
    ]
    results = [e for e in found if e["kind"] == "result"]
    assert [r["ok"] for r in results] == [False] * 5
    assert [r["output"] for r in results] == [r["message"] for r in refusals]
    assert _replies(agent) == ["reject"] * 5
    assert _tree(root) == before


def test_an_ask_shows_its_card_and_waits_however_far_the_clock_runs(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await _ready(stream)
            await prompt(client, steps(_bash("ls /elsewhere")))
            asked = await stream.kind("approval")
            agent.clock.advance(10**9)
            await loop_idle()
            waiting = list(agent.sessions.session(TAB).pending)
            await answer(client, asked["request"], "once")
            rest = await stream.until(turn_end)
        return asked, waiting, rest

    asked, waiting, rest = asyncio.run(asyncio.wait_for(body(), 60))
    assert (asked["subject"], asked["reason"]) == ("ls /elsewhere", "other_program")
    assert asked["answers"] == ["once", "conversation", "deny"] and asked["card"]
    assert waiting == [asked["request"]]
    assert kinds(rest)[:2] == ["answered", "result"]
    assert rest[1]["ok"]
    assert _replies(agent) == ["once"]


def test_a_closed_tab_rejects_its_pending_request_after_the_grace(agent):
    async def body():
        async with served(agent) as client:
            async with opened(client) as stream:
                await _ready(stream)
                await prompt(client, steps(_bash("ls /elsewhere")))
                await stream.kind("approval")
                tab = agent.sessions.session(TAB)
            await expire(agent)
            await eventually(lambda: tab.stopped)
            await eventually(lambda: _replies(agent))
        return tab

    tab = asyncio.run(asyncio.wait_for(body(), 60))
    refusal = next(event for event in tab.buffer.after(0) if event["kind"] == "refusal")
    assert (refusal["by"], refusal["reason"]) == ("closed", "other_program")
    assert [e["verdict"] for e in tab.buffer.after(0) if e["kind"] == "answered"] == ["deny"]
    assert _replies(agent) == ["reject"]
    assert tab.adapter._server.process.returncode is not None


def test_a_conversation_resumes_by_the_id_opencode_gave_it(agent):
    async def body():
        async with served(agent) as client:
            async with opened(client) as stream:
                await _ready(stream)
                await prompt(client, "remember me")
                ended = (await stream.until(turn_end))[-1]
            async with opened(client, tab="tab-2", resume=ended["session_id"]) as stream:
                await stream.next()
                return ended, await stream.next()

    ended, resumed = asyncio.run(body())
    assert "_" in ended["session_id"]
    assert (resumed["session_id"], resumed["resumed"]) == (ended["session_id"], True)
