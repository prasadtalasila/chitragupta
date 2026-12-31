import asyncio
import json

from chitragupta.core import security_log
from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.webapp.agent import _approval
from chitragupta.webapp.agent.adapter import ApprovalRequest, Withdrawn
from tests.webapp.agent.test_session import _drained, _patch, _request, made  # noqa: F401


def _events(found):
    log = security_log.path(found.layout.root)
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def test_a_card_logs_its_decision_and_the_persons_answer(made):  # noqa: F811
    found, adapter = made

    async def body():
        await found.start()
        adapter.session_id = "conv-1"
        adapter.queue.put_nowait(_patch("r1", "content/drafts/a.md"))
        await _drained(adapter)
        await found.answer("r1", "once")

    asyncio.run(body())
    decision, answer = _events(found)
    assert decision["event"] == "decision"
    assert (decision["surface"], decision["harness"], decision["session"]) == (
        "webapp",
        "claude",
        "conv-1",
    )
    assert (decision["id"], decision["scope"], decision["verdict"]) == ("call-r1", "read", "ask")
    assert decision["offered"] == ["once", "draft", "conversation", "deny"]
    assert decision["call"]["path"] == "content/drafts/a.md"
    assert answer == {
        **answer,
        "event": "answer",
        "id": "call-r1",
        "answer": "once",
        "by": "person",
    }


def test_a_refused_call_logs_its_reason_and_message(made):  # noqa: F811
    found, adapter = made

    async def body():
        await found.start()
        adapter.queue.put_nowait(_request("r1", tool="Bash"))
        await _drained(adapter)

    asyncio.run(body())
    [decision] = _events(found)
    assert decision["verdict"] in ("ask", "deny")
    assert decision["call"] == {"tool": "Bash", "line": "ls /elsewhere", "truncated": False}


def test_a_card_withdrawn_unanswered_logs_closed(made):  # noqa: F811
    found, adapter = made

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", "content/drafts/a.md"))
        await _drained(adapter)
        adapter.queue.put_nowait(Withdrawn("r1", "interrupt"))
        await _drained(adapter)

    asyncio.run(body())
    assert [e.get("answer") for e in _events(found)] == [None, "closed"]


def test_cards_left_open_when_the_conversation_closes_log_closed(made):  # noqa: F811
    found, adapter = made

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", "content/drafts/a.md"))
        await _drained(adapter)
        await found.close()

    asyncio.run(body())
    assert _events(found)[-1]["answer"] == "closed"


def test_an_error_building_the_log_event_leaves_the_card(made, monkeypatch):  # noqa: F811
    found, adapter = made

    def broken(*args):
        raise ValueError("bad request")

    monkeypatch.setattr(_approval, "logged_decision", broken)

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", "content/drafts/a.md"))
        await _drained(adapter)

    asyncio.run(body())
    assert list(found.pending) == ["r1"]
    [decision] = _events(found)
    assert (decision["event"], decision["id"], decision["verdict"]) == (
        "decision",
        "call-r1",
        "ask",
    )
    assert decision["unlogged"] == "ValueError"


def test_a_line_holding_a_lone_surrogate_logs_its_decision(made):  # noqa: F811
    found, adapter = made

    async def body():
        await found.start()
        adapter.queue.put_nowait(_request("r1", Command("echo \ud800"), tool="Bash"))
        await _drained(adapter)

    asyncio.run(body())
    [decision] = _events(found)
    assert (decision["event"], decision["id"]) == ("decision", "call-r1")
    assert decision["call"]["line"] == "echo \ud800"


def _edit(request, path):
    action = WriteFile(path)
    return ApprovalRequest(request, f"call-{request}", None, "Edit", {}, action, (action,))


def test_a_conversation_answer_holds_the_next_edit_and_logs_who_answered(made):  # noqa: F811
    found, adapter = made
    draft, scope_md = "content/drafts/digest/dta/digest.md", "content/dossiers/digest/dta/scope.md"

    async def body():
        await found.start()
        found.scope_file.bind(draft)
        adapter.queue.put_nowait(_edit("r1", scope_md))
        await _drained(adapter)
        await found.answer("r1", "conversation")
        adapter.queue.put_nowait(_edit("r2", scope_md))
        await _drained(adapter)

    asyncio.run(body())
    assert [answer[:2] for answer in adapter.answers] == [("r1", True), ("r2", True)]
    assert [event["kind"] for event in found.buffer.after(0)] == ["approval", "answered"]
    logged = [(e["event"], e["id"], e.get("answer"), e.get("by")) for e in _events(found)]
    assert logged == [
        ("decision", "call-r1", None, None),
        ("answer", "call-r1", "conversation", "person"),
        ("decision", "call-r2", None, None),
        ("answer", "call-r2", "conversation", "grant"),
    ]
