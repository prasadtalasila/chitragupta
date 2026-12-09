import asyncio
import shutil

import pytest

from tests.webapp.agent.agent_app import (
    TAB,
    answer,
    bash,
    eventually,
    kinds,
    opened,
    prompt,
    served,
    steps,
    turn_end,
)
from tests.webapp.agent.bound_app import (
    NEW,
    NEW_TEXT,
    PASSING,
    bound_agent,
    calls,
    choose,
    collect,
    edit,
    gates,
    roll_back,
    seen,
)

REFERENCES = f"python -m chitragupta.draft references {PASSING}"
SED = f"sed -i s/Staleness/Freshness/ {PASSING}"


@pytest.fixture
def agent(isolated_config, tmp_path, app_dir, monkeypatch):
    return bound_agent(tmp_path, app_dir, monkeypatch)


async def _bound(client, stream, draft=PASSING):
    await stream.next()
    await choose(client, draft)
    return await stream.kind("gate")


async def _turn(client, stream, *items, gated=1):
    await prompt(client, steps(*items))
    return await collect(stream, seen(("turn_end", 1), ("gate", gated)))


def test_an_edit_and_draft_references_each_give_one_gate_naming_their_call(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            bound = await _bound(client, stream)
            edited = await _turn(client, stream, edit())
            referenced = await _turn(client, stream, bash(REFERENCES, run=1))
            await prompt(client, steps({"text": "idle"}))
            quiet = await stream.until(turn_end)
        return bound, edited, referenced, quiet

    bound, edited, referenced, quiet = asyncio.run(body())
    assert (bound["trigger"], bound["ok"]) == ("bind", True)
    assert gates(edited) == [("call", call) for call in calls(edited, "Edit")]
    assert "approval" not in kinds(referenced)
    assert gates(referenced) == [("call", call) for call in calls(referenced, "Bash")]
    assert gates(quiet) == []


@pytest.mark.skipif(shutil.which("sed") is None, reason="needs sed")
def test_a_once_approved_sed_gives_one_gate(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await _bound(client, stream)
            await prompt(client, steps(bash(SED, run=1)))
            asked = await stream.kind("approval")
            await answer(client, asked["request"], "once")
            found = await collect(stream, seen(("turn_end", 1), ("gate", 1)))
        return asked, found

    asked, found = asyncio.run(body())
    assert asked["reason"] == "other_program"
    assert gates(found) == [("call", asked["call"])]
    assert "Freshness" in (agent.root / PASSING).read_text(encoding="utf-8")


def test_a_subagents_edit_after_the_turn_gives_one_gate_naming_its_call(agent):
    later = {"later": [edit(agent="sub-1"), {"background": []}]}

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await _bound(client, stream)
            await prompt(client, steps({"background": ["t1"]}, {"text": "parent"}, later))
            found = await collect(stream, seen(("turn_end", 1), ("gate", 1)))
            session = agent.sessions.session(TAB)
            await eventually(lambda: session.background == ())
        return found

    found = asyncio.run(body())
    (sub,) = [event for event in found if event["kind"] == "command" and event["agent"]]
    assert gates(found) == [("call", sub["call"])]
    assert kinds(found).index("turn_end") < kinds(found).index("gate")


def test_a_rollback_restores_the_bind_snapshot_and_gates_it(agent):
    original = (agent.root / PASSING).read_bytes()

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await _bound(client, stream)
            await _turn(client, stream, edit())
            changed = (agent.root / PASSING).read_bytes()
            reply = await roll_back(client)
            found = await collect(stream, seen(("rollback", 1), ("gate", 1)))
            binding = agent.sessions.session(TAB).session_event()["binding"]
        return changed, reply, found, binding

    changed, reply, found, binding = asyncio.run(body())
    assert NEW_TEXT.encode() in changed
    assert (agent.root / PASSING).read_bytes() == original
    assert reply.status_code == 200
    event = next(event for event in found if event["kind"] == "rollback")
    assert reply.json() == {key: event[key] for key in reply.json()}
    assert (event["draft"], event["restored_from"]) == (PASSING, binding["snapshot"])
    assert PASSING in event["restored"] and "webapp-before-rollback-" in event["saved_as"]
    assert gates(found) == [("rollback", None)]


def test_a_rollback_waits_for_the_turn_the_card_and_the_background_subagent(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await _bound(client, stream)
            await prompt(client, steps({"text": "a b c", "chunks": 3, "delay": 0.5}))
            await stream.kind("text")
            found = [await roll_back(client)]
            await stream.until(turn_end)
            await prompt(client, steps(bash("ls /elsewhere")))
            card = await stream.kind("approval")
            found.append(await roll_back(client))
            await answer(client, card["request"], "deny")
            await stream.until(turn_end)
            await prompt(client, steps({"background": ["t1"]}))
            await stream.until(turn_end)
            found.append(await roll_back(client))
            await prompt(client, steps({"background": []}))
            await stream.until(turn_end)
            found.append(await roll_back(client))
        return found

    found = asyncio.run(body())
    assert [reply.status_code for reply in found] == [409, 409, 409, 200]
    assert "background subagent" in found[0].json()["detail"]


def test_no_rollback_for_a_new_draft_none_unbound_and_a_refusal_once_the_draft_is_gone(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            unbound = await roll_back(client)
            await choose(client, NEW)
            new = await roll_back(client)
            await choose(client, PASSING)
            await stream.kind("gate")
            (agent.root / PASSING).unlink()
            gone = await roll_back(client)
        return unbound, new, gone

    unbound, new, gone = asyncio.run(body())
    assert unbound.status_code == new.status_code == 409
    assert "nothing to roll back" in new.json()["detail"]
    assert gone.status_code == 404
    assert gone.json()["refusal"]["message"].startswith("No such draft:")


SPAWN = {"spawn": "child task", "child": [{"text": "working"}], "open": True}


def test_a_rollback_waits_for_a_codex_spawned_agent_until_its_turn_completes(
    isolated_config, tmp_path, app_dir, monkeypatch
):
    agent = bound_agent(tmp_path, app_dir, monkeypatch, harness="codex")

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await _bound(client, stream)
            session = agent.sessions.session(TAB)
            await prompt(client, steps(SPAWN, {"text": "parent"}))
            await stream.until(turn_end)
            running = session.background
            found = [await roll_back(client)]
            await prompt(client, steps({"close": True}, {"text": "done"}))
            await stream.until(turn_end)
            await eventually(lambda: session.background == ())
            found.append(await roll_back(client))
        return running, found

    running, found = asyncio.run(body())
    assert len(running) == 1
    assert [reply.status_code for reply in found] == [409, 200]
    assert "background subagent" in found[0].json()["detail"]


def test_a_codex_process_that_exits_ends_its_spawned_agents(
    isolated_config, tmp_path, app_dir, monkeypatch
):
    agent = bound_agent(tmp_path, app_dir, monkeypatch, harness="codex")

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await _bound(client, stream)
            session = agent.sessions.session(TAB)
            await prompt(client, steps(SPAWN, {"text": "parent"}))
            await stream.until(turn_end)
            running = session.background
            await prompt(client, steps({"exit": 1}))
            await stream.until(turn_end)
            await eventually(lambda: session.background == ())
            return running

    assert len(asyncio.run(body())) == 1
