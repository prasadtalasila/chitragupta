import asyncio
import json
import shutil

import pytest

from chitragupta.core import config
from chitragupta.webapp.agent import session as session_module
from tests.conftest import REPO_ROOT
from tests.webapp.agent.agent_app import (
    TAB,
    answer,
    eventually,
    expire,
    kinds,
    make_agent,
    opened,
    prompt,
    served,
    steps,
    turn_end,
)

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"


@pytest.fixture
def root(tmp_path, monkeypatch):
    found = tmp_path / "sample"
    shutil.copytree(SAMPLE, found)
    monkeypatch.setattr(config, "DRAFTS_DIR", found / "content" / "drafts")
    monkeypatch.setattr(config, "SPECS_DIR", found / "content" / "specs")
    return found


@pytest.fixture
def agent(tmp_path, root, app_dir, monkeypatch):
    return make_agent(tmp_path, root, app_dir, monkeypatch, harness="codex")


def _tree(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for top in ("content", "papers")
        for path in sorted((root / top).rglob("*"))
        if path.is_file()
    }


def _decisions(agent):
    path = agent.state / "answers.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return [json.loads(line)["result"]["decision"] for line in lines]


def test_nothing_under_content_or_papers_is_written_without_an_allow(agent, root):
    before = _tree(root)
    calls = [
        {"patch": ["content/.webapp/planted.md"]},
        {"command": "cat ~/.codex/auth.json"},
        {"patch": ["content/drafts/new-chapter.md", "papers/new.bib"]},
        {"patch": ["content/drafts/new-chapter.md"]},
        {"command": "touch content/drafts/new-chapter.md"},
        {"text": "nothing written"},
    ]

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(*calls))
            found = []
            while not found or found[-1]["kind"] != "turn_end":
                found.append(await stream.next())
                if found[-1]["kind"] == "approval":
                    await answer(client, found[-1]["request"], "deny")
        return found

    found = asyncio.run(body())
    refusals = [e for e in found if e["kind"] == "refusal"]
    assert [(r["by"], r["subject"]) for r in refusals] == [
        ("policy", "content/.webapp/planted.md"),
        ("policy", "cat ~/.codex/auth.json"),
        ("policy", "content/drafts/new-chapter.md, papers/new.bib"),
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
    assert _decisions(agent) == ["decline"] * 5
    assert _tree(root) == before


def test_an_ask_shows_its_card_and_waits_however_far_the_clock_runs(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps({"command": "ls papers"}))
            asked = await stream.kind("approval")
            agent.clock.advance(10**9)
            await asyncio.sleep(0.5)
            waiting = list(agent.sessions.session(TAB).pending)
            await answer(client, asked["request"], "deny")
            rest = await stream.until(turn_end)
        return asked, waiting, rest

    asked, waiting, rest = asyncio.run(body())
    assert (asked["subject"], asked["reason"]) == ("ls papers", "other_program")
    assert asked["answers"] == ["once", "conversation", "deny"] and asked["card"]
    assert waiting == [asked["request"]]
    assert kinds(rest)[:3] == ["answered", "refusal", "result"]
    assert (rest[1]["by"], rest[1]["message"]) == ("person", session_module.BY_PERSON)
    assert (rest[2]["ok"], rest[2]["output"]) == (False, session_module.BY_PERSON)


def test_a_closed_tab_declines_its_pending_request_after_the_grace(agent):
    async def body():
        async with served(agent) as client:
            async with opened(client) as stream:
                await stream.next()
                await prompt(client, steps({"command": "ls papers"}))
                await stream.kind("approval")
                tab = agent.sessions.session(TAB)
            await expire(agent)
            await eventually(lambda: tab.stopped)
            await eventually(lambda: _decisions(agent))
        return tab

    tab = asyncio.run(body())
    refusal = next(event for event in tab.buffer if event["kind"] == "refusal")
    assert (refusal["by"], refusal["reason"]) == ("closed", "other_program")
    assert [e["verdict"] for e in tab.buffer if e["kind"] == "answered"] == ["deny"]
    assert _decisions(agent) == ["decline"]
    assert tab.adapter._process.returncode is not None
