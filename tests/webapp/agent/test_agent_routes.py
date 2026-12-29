import asyncio
import json
import os
import shutil
import stat
import sys

import pytest

from chitragupta.core import config
from chitragupta.webapp.agent import _approvals as approvals_module
from chitragupta.webapp.agent import routes
from chitragupta.webapp.agent import session as session_module
from chitragupta.webapp.agent._session_kit import Checking
from tests.conftest import REPO_ROOT
from tests.webapp.agent.agent_app import (
    TAB,
    answer,
    bash,
    eventually,
    expire,
    kinds,
    make_agent,
    opened,
    prompt,
    loop_idle,
    served,
    steps,
    texts,
    turn_end,
)

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"


@pytest.fixture
def root(tmp_path):
    found = tmp_path / "project"
    (found / "content").mkdir(parents=True)
    return found


@pytest.fixture
def agent(tmp_path, root, app_dir, monkeypatch):
    return make_agent(tmp_path, root, app_dir, monkeypatch)


def test_two_prompts_share_one_process_and_the_reply_streams_after_a_202(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            start = await stream.next()
            text = steps(bash("ls /elsewhere"), {"text": "one two", "chunks": 2})
            reply = await prompt(client, text)
            asked = await stream.until(lambda event: event["kind"] == "approval")
            busy = await prompt(client, "again")
            allowed = await answer(client, asked[-1]["request"], "once")
            first = await stream.until(turn_end)
            again = await prompt(client, steps({"recall": True}))
            second = await stream.until(turn_end)
        return start, reply, asked, busy, allowed, first, again, second

    start, reply, asked, busy, allowed, first, again, second = asyncio.run(body())
    assert start == {
        "kind": "session",
        "agent": None,
        "session_id": None,
        "harness": "claude",
        "scope": "read",
        "state": "idle",
        "resumed": False,
        "resume": None,
        "binding": None,
        "background": False,
        "seq": 1,
    }
    assert (reply.status_code, reply.json()) == (202, {"turn": 1})
    assert kinds(asked) == ["prompt", "command", "approval"]
    assert asked[0]["text"].startswith("[") and asked[0]["turn"] == 1
    assert busy.status_code == 409
    assert (allowed.status_code, allowed.json()) == (200, {"verdict": "allow"})
    assert kinds(first) == ["answered", "result", "text", "text", "turn_end"]
    assert texts(first) == "one two"
    assert (again.status_code, again.json()) == (202, {"turn": 2})
    assert "one two" in texts(second)
    assert first[-1]["session_id"] == second[-1]["session_id"] is not None
    assert second[-1]["resume"] == f"claude --resume {second[-1]['session_id']}"
    seqs = [event["seq"] for event in asked + first + second]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
    assert len(agent.runs()) == 1


def test_an_interrupt_ends_a_streaming_turn_and_withdraws_a_pending_card(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps({"text": "a b c d e f", "chunks": 6, "delay": 0.4}))
            await stream.kind("text")
            stopped = await client.post("/api/agent/interrupt", json={"tab": TAB})
            streaming = await stream.until(turn_end)
            await prompt(client, steps(bash("ls /elsewhere")))
            await stream.kind("approval")
            await client.post("/api/agent/interrupt", json={"tab": TAB})
            pending = await stream.until(turn_end)
        return stopped, streaming, pending

    stopped, streaming, pending = asyncio.run(body())
    assert stopped.status_code == 202
    assert streaming[-1]["stop"] == "interrupted"
    assert kinds(pending)[:2] == ["answered", "refusal"]
    assert pending[0]["verdict"] == "deny"
    assert (pending[1]["by"], pending[1]["reason"]) == ("interrupt", "other_program")
    assert pending[-1]["stop"] == "interrupted"


def test_a_reload_within_the_grace_keeps_the_process_and_replays_the_turn(agent):
    async def body():
        async with served(agent) as client:
            async with opened(client) as stream:
                await stream.next()
                await prompt(client, steps(bash("ls /elsewhere"), {"text": "done"}))
                before = await stream.until(lambda event: event["kind"] == "approval")
            await eventually(lambda: agent.clock._waiting)
            agent.clock.advance(29)
            async with opened(client) as stream:
                replay = [await stream.next() for _ in range(4)]
                agent.clock.advance(1000)
                await loop_idle()
                verdict = await answer(client, before[-1]["request"], "once")
                rest = await stream.until(turn_end)
        return before, replay, verdict, rest

    before, replay, verdict, rest = asyncio.run(body())
    assert kinds(replay) == ["session", "prompt", "command", "approval"]
    assert replay[0]["state"] == "running"
    assert replay[1:] == before
    assert replay[0]["seq"] > before[-1]["seq"]
    assert verdict.json() == {"verdict": "allow"}
    assert texts(rest) == "done"
    assert len(agent.runs()) == 1


def test_a_page_attaching_again_is_replayed_what_it_lacks_one_event_per_run(agent):
    async def body():
        async with served(agent) as client:
            async with opened(client) as stream:
                await stream.next()
                await prompt(client, steps({"text": "abcdefghij", "chunks": 10}))
                live = await stream.until(turn_end)
            deltas = [event for event in live if event["kind"] == "text"]
            async with opened(client, after=deltas[3]["seq"]) as stream:
                cut = [await stream.next() for _ in range(3)]
            async with opened(client) as stream:
                full = [await stream.next() for _ in range(4)]
        return deltas, cut, full

    deltas, cut, full = asyncio.run(body())
    assert len(deltas) == 10
    assert kinds(cut) == ["session", "text", "turn_end"]
    assert (cut[1]["delta"], cut[1]["seq"]) == ("efghij", deltas[-1]["seq"])
    assert kinds(full) == ["session", "prompt", "text", "turn_end"]
    assert (full[2]["delta"], full[2]["seq"]) == ("abcdefghij", deltas[-1]["seq"])


def test_a_closed_tab_stops_its_process_and_denies_its_card_after_the_grace(agent):
    async def body():
        async with served(agent) as client:
            async with opened(client) as stream:
                await stream.next()
                await prompt(client, steps(bash("ls /elsewhere")))
                await stream.kind("approval")
                tab = agent.sessions.session(TAB)
            await expire(agent)
            await eventually(lambda: tab.stopped)
            gone = await prompt(client, "hello")
        return tab, gone

    tab, gone = asyncio.run(body())
    assert gone.status_code == 404
    refusal = next(event for event in tab.buffer.after(0) if event["kind"] == "refusal")
    assert (refusal["by"], refusal["reason"]) == ("closed", "other_program")
    assert [e["verdict"] for e in tab.buffer.after(0) if e["kind"] == "answered"] == ["deny"]
    assert not tab.scope_file.path.exists()
    assert tab.adapter._process.returncode is not None


def test_a_second_attach_supersedes_the_first_and_starts_no_timer(agent):
    async def body():
        async with served(agent) as client, opened(client) as first:
            await first.next()
            async with opened(client) as second:
                started = await second.next()
                closed = await first.next()
                ended = await first.rest()
            waiting = list(agent.clock._waiting)
        return started, closed, ended, waiting

    started, closed, ended, waiting = asyncio.run(body())
    assert started["kind"] == "session"
    assert (closed["kind"], closed["why"]) == ("closed", "superseded")
    assert ended == []
    assert len(waiting) == 1
    assert len(agent.runs()) == 1


def test_an_ask_waits_however_far_the_clock_runs(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(bash("ls /elsewhere")))
            asked = await stream.kind("approval")
            agent.clock.advance(10**9)
            await loop_idle()
            waiting = list(agent.sessions.session(TAB).pending)
            await answer(client, asked["request"], "deny")
            rest = await stream.until(turn_end)
        return asked, waiting, rest

    asked, waiting, rest = asyncio.run(body())
    assert waiting == [asked["request"]]
    assert kinds(rest)[:3] == ["answered", "refusal", "result"]
    assert (rest[1]["by"], rest[1]["message"]) == ("person", approvals_module.BY_PERSON)
    assert rest[2]["ok"] is False


def test_a_crash_with_a_card_pending_refuses_it(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(bash("ls /elsewhere")))
            await stream.kind("approval")
            agent.sessions.session(TAB).adapter.kill()
            return await stream.until(turn_end)

    found = asyncio.run(body())
    assert kinds(found) == ["answered", "refusal", "error", "turn_end"]
    assert found[1]["by"] == "closed"
    assert found[-1]["stop"] == "error"


def test_an_error_while_judging_refuses_the_call(agent, monkeypatch):
    def broken(*_args):
        raise RuntimeError("boom")

    monkeypatch.setattr(approvals_module, "decide_all", broken)

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps({"tool": "Read", "input": {"file_path": "content/a.md"}}))
            return await stream.until(turn_end)

    found = asyncio.run(body())
    refusal = next(event for event in found if event["kind"] == "refusal")
    assert (refusal["reason"], refusal["by"]) == ("error", "policy")
    assert next(event for event in found if event["kind"] == "result")["ok"] is False


def test_an_always_denied_line_is_refused_and_the_refusal_is_in_the_stream(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(bash("python -m chitragupta.corpus sync")))
            return await stream.until(turn_end)

    found = asyncio.run(body())
    assert "approval" not in kinds(found)
    refusal = next(event for event in found if event["kind"] == "refusal")
    assert (refusal["reason"], refusal["by"]) == ("always_denied", "policy")
    assert refusal["subject"] == "python -m chitragupta.corpus sync"
    result = next(event for event in found if event["kind"] == "result")
    assert result["ok"] is False and result["output"] == refusal["message"]


def test_an_auto_allowed_read_is_answered_without_a_card(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            read = {"tool": "Read", "input": {"file_path": "content/a.md"}}
            await prompt(client, steps(read, {"tool": "Agent", "input": {"description": "sub"}}))
            return await stream.until(turn_end)

    found = asyncio.run(body())
    assert kinds(found) == ["prompt", "command", "result", "command", "result", "turn_end"]
    assert all(event["ok"] for event in found if event["kind"] == "result")


def test_a_content_listing_is_answered_without_a_card(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            listing = bash("ls -la content/ 2>&1 | head -30")
            chain = bash("ls content; cat content/a.md | grep -c twin")
            await prompt(client, steps(listing, chain))
            return await stream.until(turn_end)

    found = asyncio.run(body())
    assert kinds(found) == ["prompt", "command", "result", "command", "result", "turn_end"]


def test_a_question_still_asks_in_the_webapp(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            ask = {"tool": "AskUserQuestion", "input": {"questions": []}}
            await prompt(client, steps(ask))
            asked = await stream.kind("approval")
            await answer(client, asked["request"], "deny")
            await stream.until(turn_end)
        return asked

    asked = asyncio.run(body())
    assert (asked["reason"], asked["answers"]) == ("unknown_tool", ["once", "deny"])


@pytest.mark.parametrize(
    "call, reason",
    [
        ({"tool": "Read", "input": {"file_path": "../outside.txt"}}, "read_outside"),
        ({"tool": "Grep", "input": {"pattern": "x"}}, "unknown_tool"),
    ],
    ids=["read_outside", "grep"],
)
def test_a_one_call_only_ask_offers_no_conversation_answer(agent, call, reason):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(call, call))
            first = await stream.kind("approval")
            refused = await answer(client, first["request"], "conversation")
            allowed = await answer(client, first["request"], "once")
            second = await stream.kind("approval")
            await answer(client, second["request"], "once")
            await stream.until(turn_end)
        return first, refused, allowed, second

    first, refused, allowed, second = asyncio.run(body())
    assert (first["reason"], first["answers"]) == (reason, ["once", "deny"])
    assert refused.status_code == 422
    assert allowed.json() == {"verdict": "allow"}
    assert (second["reason"], second["answers"]) == (reason, ["once", "deny"])


def test_a_conversation_grant_covers_its_line_but_never_a_sign_off(tmp_path, app_dir, monkeypatch):
    root = tmp_path / "sample"
    shutil.copytree(SAMPLE, root)
    monkeypatch.setattr(config, "DRAFTS_DIR", root / "content" / "drafts")
    monkeypatch.setattr(config, "SPECS_DIR", root / "content" / "specs")
    agent = make_agent(tmp_path, root, app_dir, monkeypatch)
    sign = "python -m chitragupta.draft spec sign content/drafts/twin-basics --by Ana"

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            calls = [bash("ls /elsewhere"), bash("ls /elsewhere"), bash(sign), bash(sign)]
            await prompt(client, steps(*calls))
            line = await stream.kind("approval")
            granted = await answer(client, line["request"], "conversation")
            card = await stream.kind("approval")
            refused = await answer(client, card["request"], "conversation")
            spec = root / "content" / "specs" / "twin-basics" / "spec.md"
            spec.write_text(spec.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            moved = await answer(client, card["request"], "once")
            renewed = await stream.kind("approval")
            allowed = await answer(client, card["request"], "once")
            again = await stream.kind("approval")
            await answer(client, again["request"], "deny")
            rest = await stream.until(turn_end)
        return line, granted, card, refused, moved, renewed, allowed, again, rest, stream.seen

    line, granted, card, refused, moved, renewed, allowed, again, rest, seen = asyncio.run(body())
    assert line["answers"] == ["once", "conversation", "deny"]
    assert granted.json() == {"verdict": "allow"}
    assert kinds(seen).count("approval") == 4
    assert (card["reason"], card["answers"]) == ("sign_off", ["once", "deny"])
    assert "YOU approved outline `content/drafts/twin-basics`" in card["card"]
    assert "unreadable" not in card["card"] and "`Ana`" in card["card"]
    assert refused.status_code == 422
    assert moved.status_code == 409
    assert renewed["request"] == card["request"] and renewed["card"] != card["card"]
    assert allowed.json() == {"verdict": "allow"}
    assert again["reason"] == "sign_off" and again["request"] != card["request"]
    assert rest[1]["by"] == "person"


def test_once_runs_exactly_that_command_once_through_the_guard(tmp_path, app_dir, monkeypatch):
    root = tmp_path / "sample"
    shutil.copytree(SAMPLE, root)
    for name in [name for name in os.environ if name.startswith("COV_CORE")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("PYTHONPATH", str(REPO_ROOT))
    agent = make_agent(tmp_path, root, app_dir, monkeypatch)
    draft = "content/drafts/dt-overview/survey.md"
    line = f"python -m chitragupta.draft dossier snapshot {draft} --label probe"

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(bash(line, run=2)))
            asked = await stream.kind("approval")
            scope_file = agent.sessions.session(TAB).scope_file
            await answer(client, asked["request"], "once")
            result = await stream.kind("result")
            text = scope_file.path.read_text(encoding="utf-8")
            left = sorted(path.name for path in agent.scopes.path.iterdir())
            await stream.until(turn_end)
        return asked, result, text, left, scope_file.path.name

    asked, result, text, left, name = asyncio.run(body())
    assert asked["reason"] == "first_write" and asked["answers"] == ["once", "draft", "deny"]
    assert asked["bind"] == draft
    assert asked["why"].startswith(f"First write to `{draft}`")
    first, second = json.loads(result["output"])
    assert first["code"] == 0, first["stderr"]
    assert second["code"] == 1 and "may only read" in second["stderr"]
    assert text == "read\n"
    assert left == sorted(["claude-settings.json", name])
    versions = root / "content" / "dossiers" / "dt-overview" / "survey" / "versions"
    assert sorted(path.name for path in versions.iterdir()) == ["001-probe"]


def test_a_new_conversation_starts_afresh_at_read_with_no_grant(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            await prompt(client, steps(bash("ls /elsewhere")))
            asked = await stream.kind("approval")
            await answer(client, asked["request"], "conversation")
            ended = await stream.kind("turn_end")
            renewed = await client.post("/api/agent/new", json={"tab": TAB})
            fresh = await stream.kind("session")
            await prompt(client, steps(bash("ls /elsewhere")))
            again = await stream.kind("approval")
            text = agent.sessions.session(TAB).scope_file.path.read_text(encoding="utf-8")
        return ended, renewed, fresh, again, text

    ended, renewed, fresh, again, text = asyncio.run(body())
    assert ended["session_id"] is not None
    assert renewed.status_code == 202
    assert (fresh["session_id"], fresh["scope"], fresh["state"]) == (None, "read", "idle")
    assert again["reason"] == "other_program"
    assert text == "read\n"
    runs = agent.runs()
    assert len(runs) == 2 and not any("--resume" in run["argv"] for run in runs)


def test_the_returned_session_id_resumes_the_conversation(agent):
    async def body():
        async with served(agent) as client:
            async with opened(client) as stream:
                await stream.next()
                await prompt(client, "remember this")
                ended = await stream.kind("turn_end")
            async with opened(client, tab="tab-2", resume=ended["session_id"]) as stream:
                started = await stream.next()
                await prompt(client, steps({"recall": True}), tab="tab-2")
                recalled = await stream.until(turn_end)
        return ended, started, recalled

    ended, started, recalled = asyncio.run(body())
    assert (started["session_id"], started["resumed"]) == (ended["session_id"], True)
    assert "remember this" in texts(recalled)
    assert agent.runs()[1]["argv"][-2:] == ["--resume", ended["session_id"]]


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX modes")
def test_the_scope_directory_is_private_and_gone_after_shutdown(agent):
    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            scope_file = agent.sessions.session(TAB).scope_file.path
            modes = {
                path.name: stat.S_IMODE(path.stat().st_mode)
                for path in [agent.scopes.path, *agent.scopes.path.iterdir()]
            }
        return scope_file, modes

    scope_file, modes = asyncio.run(body())
    assert modes == {
        agent.scopes.path.name: 0o700,
        "claude-settings.json": 0o600,
        scope_file.name: 0o600,
    }
    assert not scope_file.exists()
    agent.scopes.remove()
    assert not agent.scopes.path.exists()


@pytest.mark.parametrize(
    "path, body, status",
    [
        ("session", {"tab": "bad tab"}, 422),
        ("session", {"tab": "x" * 65}, 422),
        ("session", {"tab": TAB, "resume": "--dangerously-skip-permissions"}, 422),
        ("session", {"tab": TAB, "extra": 1}, 422),
        ("session", {"tab": TAB, "after": -1}, 422),
        ("session", {"tab": TAB, "after": "x"}, 422),
        ("prompt", {"tab": TAB, "text": "hi"}, 404),
        ("prompt", {"tab": TAB, "text": ""}, 422),
        ("approval", {"tab": TAB, "request": "r", "answer": "once"}, 404),
        ("approval", {"tab": TAB, "request": "r", "answer": "draft"}, 404),
        ("approval", {"tab": TAB, "request": "r", "answer": "always"}, 422),
        ("scope", {"tab": TAB, "draft": None}, 404),
        ("scope", {"tab": TAB, "draft": "content/drafts/a.md"}, 404),
        ("scope", {"tab": TAB}, 422),
        ("scope", {"tab": TAB, "draft": "content/drafts/figures/a.md"}, 422),
        ("scope", {"tab": TAB, "draft": "content/drafts/a.pdf"}, 422),
        ("scope", {"tab": TAB, "draft": "content/drafts/../../config.toml"}, 422),
        ("rollback", {"tab": TAB}, 404),
        ("interrupt", {"tab": TAB}, 404),
        ("new", {"tab": TAB}, 404),
    ],
)
def test_a_route_refuses_a_bad_body_or_a_missing_session(agent, path, body, status):
    async def call():
        async with served(agent) as client:
            return await client.post(f"/api/agent/{path}", json=body)

    assert asyncio.run(call()).status_code == status


def test_an_answer_must_name_a_pending_request_of_this_session(agent):
    async def body():
        async with (
            served(agent) as client,
            opened(client) as stream,
            opened(client, "tab-2") as other,
        ):
            await stream.next()
            await other.next()
            await prompt(client, steps(bash("ls /elsewhere")))
            asked = await stream.kind("approval")
            elsewhere = await answer(client, asked["request"], "once", tab="tab-2")
            once = await answer(client, asked["request"], "once")
            twice = await answer(client, asked["request"], "once")
        return elsewhere, once, twice

    elsewhere, once, twice = asyncio.run(body())
    assert (elsewhere.status_code, once.status_code, twice.status_code) == (404, 200, 404)


def test_no_session_opens_while_the_server_stops(agent):
    async def body():
        async with served(agent) as client:
            await agent.sessions.stop_all()
            return await client.post("/api/agent/session", json={"tab": TAB})

    assert asyncio.run(body()).status_code == 503


def test_a_quiet_stream_sends_a_keepalive_comment(agent):
    async def body():
        subscriber = session_module.Subscriber()
        stream = routes.stream(subscriber, keepalive=0.01)
        first = await anext(stream)
        subscriber.put({"kind": "closed", "seq": 3, "agent": None, "why": "superseded"})
        second = await anext(stream)
        subscriber.end()
        return first, second, [chunk async for chunk in stream]

    first, second, rest = asyncio.run(body())
    assert first == routes.KEEPALIVE_COMMENT
    assert second.startswith(b"id: 3\nevent: closed\n")
    assert rest == []


def test_a_stream_that_ends_before_its_first_event_still_reports_the_tab_closed():
    closed = []

    async def body():
        subscriber = session_module.Subscriber()
        response = routes.EventStream(routes.stream(subscriber), lambda: closed.append(True))

        async def receive():
            return {"type": "http.disconnect"}

        async def send(_message):
            pass

        scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}}
        await response(scope, receive, send)

    asyncio.run(body())
    assert closed == [True]


def test_a_prompt_while_the_agent_starts_is_refused_with_409(agent, monkeypatch):
    async def starting(_self, _text, _choice):
        raise session_module.Starting

    monkeypatch.setattr(session_module.Session, "prompt", starting)

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            return await client.post("/api/agent/prompt", json={"tab": TAB, "text": "hi"})

    refused = asyncio.run(body())
    assert refused.status_code == 409
    assert refused.json() == {"detail": routes.REFUSALS[session_module.Starting][1]}
    assert "starting" in refused.json()["detail"]


def test_a_request_while_the_last_answer_is_checked_says_so():
    status, said = routes.REFUSALS[Checking]
    assert (status, said) == (409, "The last answer is still being checked.")
