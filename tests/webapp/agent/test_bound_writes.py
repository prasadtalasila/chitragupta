import asyncio

import pytest

from chitragupta.webapp._routes._authored import ROLLING, WRITING
from tests.webapp._tree import tree_state
from tests.webapp.agent.agent_app import (
    TAB,
    answer,
    bash,
    eventually,
    opened,
    prompt,
    served,
    steps,
    turn_end,
)
from tests.webapp.agent.bound_app import (
    OTHER,
    PASSING,
    bound_agent,
    choose,
    collect,
    edit,
    roll_back,
)

NONE = "0" * 64


@pytest.fixture
def agent(isolated_config, tmp_path, app_dir, monkeypatch):
    return bound_agent(tmp_path, app_dir, monkeypatch)


async def _references(client):
    confirmed = await client.post(
        "/api/confirm", json={"route": "/api/draft/references", "body": {"draft": PASSING}}
    )
    body = {"draft": PASSING, "expect": confirmed.json()["expect"]}
    return await client.post("/api/draft/references", json=body)


async def _save(client):
    text = (await client.get("/api/draft/text", params={"draft": PASSING})).json()
    saved = {"draft": PASSING, "text": text["text"] + "\nSaved.\n", "expect": text["expect"]}
    return await client.post("/api/draft/text", json=saved)


async def _writes(client):
    sent = {"query": "q", "refs": [], "draft": PASSING, "heading": "h", "expect": NONE}
    carried = {"source": OTHER, "target": PASSING, "end": True, "expect": {}, "plan_digest": NONE}
    filed = {"draft": PASSING, "name": "scope.md", "text": "x", "expect": NONE}
    return {
        "save": await _save(client),
        "references": await _references(client),
        "dossier file": await client.post("/api/draft/dossier/file", json=filed),
        "query send": await client.post("/api/draft/query/send", json={**sent, "apply": True}),
        "carry": await client.post("/api/draft/carry/apply", json=carried),
        "skeleton": await client.post(
            "/api/draft/dossier/skeleton/keep", json={"draft": PASSING, "expect": NONE}
        ),
    }


def _refused(reply):
    return reply.status_code == 409 and reply.json()["refusal"]["message"] == WRITING


def _rolling(reply):
    return reply.status_code == 409 and reply.json()["refusal"]["message"] == ROLLING


async def _ineligible(client):
    found = (await client.get("/api/draft/carry/targets", params={"draft": OTHER})).json()
    return [item["reason"] for item in found["ineligible"] if item["draft"] == PASSING]


def _drafts(agent):
    content = agent.root / "content"
    journal = ("twin-basics/ch-staleness/authorship",)
    return tree_state(content / "drafts"), tree_state(content / "dossiers", exclude=journal)


def test_every_write_to_the_bound_draft_waits_for_its_background_subagent(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await choose(client, PASSING)
            await stream.kind("gate")
            await prompt(client, steps({"background": ["t1"]}))
            await stream.until(turn_end)
            session = agent.sessions.session(TAB)
            state = (session.running, session.background)
            before = _drafts(agent)
            waiting = await _writes(client), await _ineligible(client)
            after = _drafts(agent)
            await prompt(client, steps({"background": []}))
            await stream.until(turn_end)
            ended = await _writes(client), await _ineligible(client)
        return state, before == after, waiting, ended

    state, unchanged, (waiting, folded), (ended, eligible) = asyncio.run(body())
    assert state == (False, ("t1",))
    assert unchanged
    assert {name: _refused(reply) for name, reply in waiting.items()} == dict.fromkeys(
        waiting, True
    )
    assert folded == [WRITING]
    assert not any(_refused(reply) for reply in ended.values())
    assert ended["save"].status_code == 200
    assert eligible == []


def test_a_card_a_background_subagent_raised_after_the_turn_can_still_be_answered(agent):
    later = {"later": [bash("ls /elsewhere", agent="sub-1"), {"background": []}]}

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await choose(client, PASSING)
            await stream.kind("gate")
            await prompt(client, steps({"background": ["t1"]}, {"text": "parent"}, later))
            card = await stream.kind("approval")
            session = agent.sessions.session(TAB)
            state = (session.running, bool(session.pending))
            waiting = await _save(client)
            answered = await answer(client, card["request"], "deny")
            await eventually(lambda: not session.working)
            saved = await _save(client)
        return state, waiting, answered, saved

    state, waiting, answered, saved = asyncio.run(body())
    assert state == (False, True)
    assert _refused(waiting)
    assert answered.json() == {"verdict": "deny"}
    assert saved.status_code == 200


def test_every_write_to_the_bound_draft_waits_for_its_rollback(agent, monkeypatch):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await choose(client, PASSING)
            await stream.kind("gate")
            await prompt(client, steps(edit()))
            await stream.until(turn_end)
            session = agent.sessions.session(TAB)
            gate, settled = asyncio.Event(), session._runs.settled

            async def held():
                await gate.wait()
                await settled()

            monkeypatch.setattr(session._runs, "settled", held)
            rolling = asyncio.create_task(roll_back(client))
            await eventually(lambda: session.rolling)
            before = _drafts(agent)
            waiting = await _writes(client)
            after = _drafts(agent)
            gate.set()
            rolled = await rolling
        return before == after, waiting, rolled, session.rolling

    unchanged, waiting, rolled, still = asyncio.run(body())
    assert unchanged
    assert {name: _rolling(reply) for name, reply in waiting.items()} == dict.fromkeys(
        waiting, True
    )
    assert rolled.status_code == 200
    assert not still


async def _interrupt(client):
    return await client.post("/api/agent/interrupt", json={"tab": TAB})


def _states(events):
    return [event["background"] for event in events if event["kind"] == "session"]


def test_stop_ends_a_background_subagent_once_its_parents_turn_has_ended(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await choose(client, PASSING)
            await stream.kind("gate")
            await prompt(client, steps({"background": ["t1"]}))
            seen = await collect(stream, lambda found: found and turn_end(found[-1]))
            session = agent.sessions.session(TAB)
            refused = await _save(client)
            stopped = await _interrupt(client)
            seen.append(await stream.kind("session"))
            saved = await _save(client)
        return _states(seen), session.background, refused, stopped, saved

    states, background, refused, stopped, saved = asyncio.run(body())
    assert states[-2:] == [True, False]
    assert background == ()
    assert _refused(refused)
    assert stopped.status_code == 202
    assert saved.status_code == 200


SPAWN = {"spawn": "child task", "child": [{"text": "working"}], "open": True}


def test_stop_ends_a_codex_spawned_agent_once_its_parents_turn_has_ended(
    isolated_config, tmp_path, app_dir, monkeypatch
):
    agent = bound_agent(tmp_path, app_dir, monkeypatch, harness="codex")

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await choose(client, PASSING)
            await stream.kind("gate")
            await prompt(client, steps(SPAWN, {"text": "parent"}))
            await stream.until(turn_end)
            session = agent.sessions.session(TAB)
            running = session.background
            await _interrupt(client)
            await eventually(lambda: session.background == ())
            saved = await _save(client)
        return running, saved

    running, saved = asyncio.run(body())
    assert len(running) == 1
    assert saved.status_code == 200
