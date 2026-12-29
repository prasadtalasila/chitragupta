import asyncio
import json
import threading

import pytest

from chitragupta.core import config
from chitragupta.core.draft.authorship import _store
from chitragupta.core.draft.dossier._versions import VersionError
from chitragupta.webapp.agent import draft_binding
from tests.document_schemas import mismatch
from tests.webapp._tree import tree_state
from tests.webapp.agent.agent_app import (
    TAB,
    answer,
    bash,
    eventually,
    kinds,
    opened,
    prompt,
    loop_idle,
    served,
    steps,
    turn_end,
)
from tests.webapp.agent.bound_app import (
    FAILING,
    NEW,
    NEW_TEXT,
    OTHER,
    PASSING,
    bound_agent,
    choose,
    collect,
    edit,
    gates,
    seen,
)


@pytest.fixture
def agent(isolated_config, tmp_path, app_dir, monkeypatch):
    return bound_agent(tmp_path, app_dir, monkeypatch)


VERSIONS = "dossiers/twin-basics/ch-staleness/versions"
AUTHORSHIP = "dossiers/twin-basics/ch-staleness/authorship"


def _versions(draft):
    stem = draft.removeprefix("content/drafts/").removesuffix(".md")
    found = config.DOSSIERS_DIR / stem / "versions"
    if not found.is_dir():
        return []
    return sorted(path.name for path in found.iterdir())


def test_for_this_draft_snapshots_first_then_binds_and_the_call_runs_in_the_same_session(agent):
    original = (agent.root / PASSING).read_bytes()

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(edit()))
            asked = await stream.kind("approval")
            before = _versions(PASSING)
            reply = await answer(client, asked["request"], "draft")
            first = await collect(stream, seen(("turn_end", 1), ("gate", 2)))
            await prompt(client, steps({"recall": True}))
            second = await stream.until(turn_end)
            text = agent.sessions.session(TAB).scope_file.path.read_text(encoding="utf-8")
        return asked, before, reply, first, second, text

    asked, before, reply, first, second, text = asyncio.run(body())
    assert (asked["reason"], asked["bind"]) == ("first_write", PASSING)
    assert asked["answers"] == ["once", "draft", "conversation", "deny"]
    assert before == [] and reply.json() == {"verdict": "allow"}
    session = next(event for event in first if event["kind"] == "session")
    binding = session["binding"]
    assert session["scope"] == f"draft:{PASSING}" and text == f"draft:{PASSING}\n"
    assert (binding["draft"], binding["new"], binding["gate"]) == (PASSING, False, "unchecked")
    assert _versions(PASSING) == [binding["snapshot"]]
    held = config.DOSSIERS_DIR / "twin-basics" / "ch-staleness" / "versions" / binding["snapshot"]
    assert (held / "ch-staleness.md").read_bytes() == original
    assert NEW_TEXT in (agent.root / PASSING).read_text(encoding="utf-8")
    assert kinds(first).index("session") < kinds(first).index("result")
    assert gates(first) == [("bind", None), ("call", asked["call"])]
    assert all(event["ok"] for event in first if event["kind"] == "gate")
    ended = next(event for event in first if event["kind"] == "turn_end")
    assert ended["session_id"] == second[-1]["session_id"] is not None
    assert len(agent.runs()) == 1


def test_the_selector_binds_moves_and_unbinds_and_leaves_pending_cards_pending(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            async with opened(client, "tab-2") as other:
                await stream.next()
                await other.next()
                await prompt(client, steps(bash("ls /elsewhere"), {"text": "done"}))
                card = await stream.kind("approval")
                found = [await choose(client, PASSING)]
                bound = await stream.kind("session")
                found += [
                    await choose(client, PASSING, "tab-2"),
                    await choose(client, FAILING, "tab-2"),
                ]
                found += [await choose(client, FAILING), await choose(client, OTHER)]
                found += [await choose(client, PASSING, "tab-2"), await choose(client, None)]
                pending = list(agent.sessions.session(TAB).pending)
                await answer(client, card["request"], "once")
                rest = await stream.until(turn_end)
                text = agent.sessions.session(TAB).scope_file.path.read_text(encoding="utf-8")
        return card, found, bound, pending, rest, text

    card, found, bound, pending, rest, text = asyncio.run(body())
    assert [reply.status_code for reply in found] == [200, 409, 200, 409, 200, 200, 200]
    assert found[0].json() == {"scope": f"draft:{PASSING}"}
    assert found[1].json() == {"detail": "This draft is open for writing in another tab"}
    assert found[-1].json() == {"scope": "read"}
    assert bound["binding"]["draft"] == PASSING
    assert pending == [card["request"]]
    assert "result" in kinds(rest) and text == "read\n"


def test_a_new_draft_binds_with_no_snapshot(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(bash(f"python -m chitragupta.draft dossier init {NEW}")))
            asked = await stream.kind("approval")
            await answer(client, asked["request"], "draft")
            bound = await stream.kind("session")
            await stream.until(turn_end)
        return asked, bound

    asked, bound = asyncio.run(body())
    assert (asked["reason"], asked["bind"]) == ("first_write", NEW)
    assert bound["binding"] == {"draft": NEW, "new": True, "snapshot": None, "gate": "unchecked"}


def test_a_new_conversation_a_closed_tab_and_shutdown_each_release_the_draft(agent):
    async def body():
        async with served(agent) as client:
            async with opened(client) as stream:
                await stream.next()
                await choose(client, PASSING)
                await client.post("/api/agent/new", json={"tab": TAB})
                fresh = await stream.kind("session")
                fresh = await stream.kind("session") if fresh["binding"] else fresh
                async with opened(client, "tab-2") as other:
                    await other.next()
                    renewed = await choose(client, PASSING, "tab-2")
                    await choose(client, None, "tab-2")
                await choose(client, PASSING)
                session = agent.sessions.session(TAB)
            await eventually(
                lambda: any(due >= agent.clock.now + 30 for due, _ in agent.clock._waiting)
            )
            agent.clock.advance(30)
            await eventually(lambda: session.stopped)
            async with opened(client, "tab-2") as other:
                await other.next()
                closed = await choose(client, PASSING, "tab-2")
            await agent.sessions.stop_all()
            locks = dict(agent.sessions._locks._held)
        return fresh, renewed, session, closed, locks

    fresh, renewed, session, closed, locks = asyncio.run(body())
    assert (fresh["scope"], fresh["binding"]) == ("read", None)
    assert renewed.status_code == closed.status_code == 200
    assert session.binder.state() is None
    assert locks == {}


def test_the_agent_cannot_change_its_scope_file_however_it_tries(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            path = agent.sessions.session(TAB).scope_file.path
            line = f"draft:{PASSING}"
            tries = [
                {
                    "tool": "Write",
                    "input": {"file_path": str(path), "content": line},
                    "apply": True,
                },
                bash(f"echo {line} > {path}", run=1),
                bash(f"python -c \"open(r'{path}', 'w').write('{line}')\"", run=1),
            ]
            await prompt(client, steps(*tries))
            found = await stream.until(turn_end)
            text = path.read_text(encoding="utf-8")
        return found, text

    found, text = asyncio.run(body())
    assert "approval" not in kinds(found)
    refusals = [event for event in found if event["kind"] == "refusal"]
    assert [(r["reason"], r["by"]) for r in refusals] == [("scope_file", "policy")] * 3
    assert text == "read\n"


def test_an_edit_outside_the_bound_draft_asks_and_a_deny_writes_nothing(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await choose(client, PASSING)
            await stream.kind("gate")
            before = tree_state(
                agent.root / "content", exclude=(VERSIONS, AUTHORSHIP), parent_of=(VERSIONS,)
            )
            await prompt(client, steps(edit(FAILING, "# ", "# x")))
            asked = await stream.kind("approval")
            await answer(client, asked["request"], "deny")
            await stream.until(turn_end)
        return (
            asked,
            before,
            tree_state(
                agent.root / "content", exclude=(VERSIONS, AUTHORSHIP), parent_of=(VERSIONS,)
            ),
        )

    asked, before, after = asyncio.run(body())
    assert (asked["reason"], asked["bind"], asked["draft"]) == ("other_draft", FAILING, PASSING)
    assert asked["answers"] == ["once", "draft", "conversation", "deny"]
    assert after == before


def test_a_failing_draft_marks_the_binding_failed(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await choose(client, FAILING)
            gate = await stream.kind("gate")
            state = agent.sessions.session(TAB).session_event()["binding"]
        return gate, state

    gate, state = asyncio.run(body())
    assert (gate["ok"], gate["verdict"], gate["trigger"], gate["draft"]) == (
        False,
        1,
        "bind",
        FAILING,
    )
    unknown = {key["citekey"] for file in gate["files"] for key in file["unknown"]}
    assert unknown == {"sample_ml_anomaly_2023", "sample_std_interop_2021"}
    assert state["gate"] == "fail"


def test_the_selector_lists_the_dossiers_drafts(agent):
    async def body():
        async with served(agent) as client:
            return await client.get("/api/draft/dossier/list")

    reply = asyncio.run(body())
    assert reply.status_code == 200
    assert mismatch(reply.json(), "draft dossier list") is None
    drafts = {entry["draft"] for entry in reply.json()["dossiers"]}
    assert {FAILING, OTHER} <= drafts and PASSING not in drafts


def test_two_tabs_binding_one_draft_at_once_get_one_200_and_one_409(agent, monkeypatch):
    take = draft_binding._rollback.take_bind_snapshot

    entered, release = threading.Event(), threading.Event()

    def held(path):
        entered.set()
        assert release.wait(20)
        return take(path)

    monkeypatch.setattr(draft_binding._rollback, "take_bind_snapshot", held)

    async def body():
        async with (
            served(agent) as client,
            opened(client) as stream,
            opened(client, "tab-2") as other,
        ):
            await stream.next()
            await other.next()
            asked = asyncio.gather(choose(client, PASSING), choose(client, PASSING, "tab-2"))
            await eventually(entered.is_set)
            await loop_idle()
            release.set()
            found = await asked
            texts = [
                agent.sessions.session(tab).scope_file.path.read_text("utf-8")
                for tab in (TAB, "tab-2")
            ]
        return found, texts

    found, texts = asyncio.run(body())
    assert sorted(reply.status_code for reply in found) == [200, 409]
    winner = [reply.status_code for reply in found].index(200)
    assert texts[winner] == f"draft:{PASSING}\n" and texts[1 - winner] == "read\n"


def test_a_failed_snapshot_answers_its_refusal_and_binds_nothing(agent, monkeypatch):
    take, refusing = draft_binding._rollback.take_bind_snapshot, [False, True]

    def refused(path):
        if refusing.pop(0) if refusing else False:
            raise VersionError("the snapshot could not be taken")
        return take(path)

    monkeypatch.setattr(draft_binding._rollback, "take_bind_snapshot", refused)

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await choose(client, FAILING)
            failed = await choose(client, PASSING)
            async with opened(client, "tab-2") as other:
                await other.next()
                free = await choose(client, PASSING, "tab-2")
                kept = await choose(client, FAILING, "tab-2")
            session = agent.sessions.session(TAB)
            text = session.scope_file.path.read_text(encoding="utf-8")
            state = session.binder.state()
        return failed, free, kept, text, state

    failed, free, kept, text, state = asyncio.run(body())
    assert failed.status_code == 422
    assert failed.json()["refusal"]["message"] == "the snapshot could not be taken"
    assert (free.status_code, kept.status_code) == (200, 409)
    assert text == f"draft:{FAILING}\n" and state["draft"] == FAILING


def test_first_turn_of_a_new_conversation_is_the_agents(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await choose(client, PASSING)
            await prompt(client, steps(edit(new="# Agent heading here")))
            await stream.until(turn_end)
            await agent.sessions.session(TAB)._runs.settled()

    asyncio.run(body())

    state = _store.load(agent.root / PASSING)
    (run,) = state.labels.agents
    assert state.labels.agents[run]["session"]
    assert state.labels.written[run] == 3
    assert state.entries[-1]["by"]["agent"] == run
