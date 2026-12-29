import asyncio

import pytest

from chitragupta.core.review.feedback import rewrite
from chitragupta.webapp.agent import _rewrite
from tests.webapp.agent.agent_app import TAB, bash, eventually, kinds, opened, served, steps
from tests.webapp.agent.bound_app import NEW_TEXT, PASSING, bound_agent, choose, edit
from tests.webapp.agent.rewrite_kit import new, said

WORDS = "A twin must know its own age"
REPLY = "A twin has to know its own age"
TOOLS_OFF = "Answer with the replacement words alone. Tools are off for this request."


def _claude(root):
    write = {"tool": "Write", "input": {"file_path": PASSING, "content": "x"}, "apply": True}
    return [edit(), write, bash(f"rm {PASSING}", run=1), {"tool": "Agent", "input": {}}]


def _codex(root):
    child = {"spawn": "write it", "child": [{"patch": [PASSING]}, {"command": f"rm {PASSING}"}]}
    return [{"patch": [PASSING]}, {"command": f"rm {PASSING}", "run": True}, child]


def _opencode(root):
    given = {"filePath": str(root / PASSING), "content": NEW_TEXT}
    remove = {"command": f"rm {PASSING}", "description": "d"}
    early = {"tool": "write", "input": given, "apply": True, "order": "request_first"}
    return [
        {"tool": "write", "input": given, "apply": True},
        early,
        {"tool": "bash", "input": remove},
    ]


CALLS = {"claude": (_claude, 4), "codex": (_codex, 4), "opencode": (_opencode, 3)}


@pytest.fixture(params=sorted(CALLS))
def agent(request, isolated_config, tmp_path, app_dir, monkeypatch):
    return bound_agent(tmp_path, app_dir, monkeypatch, harness=request.param), request.param


def _asked(monkeypatch, *found):
    monkeypatch.setattr(rewrite, "_prompt", lambda *_asked: steps(*found))


def test_no_call_of_a_rewrite_changes_the_draft_handed_over(agent, monkeypatch):
    agent, harness = agent
    calls, count = CALLS[harness]
    path = agent.root / PASSING
    before = path.read_bytes()

    async def body():
        async with served(agent) as client, opened(client) as stream:
            session = agent.sessions.session(TAB)
            await eventually(lambda: session.adapter.note is None)
            assert (await choose(client, PASSING)).status_code == 200
            _asked(monkeypatch, *calls(agent.root), {"text": REPLY})
            await session.rewrite(new(WORDS, draft=PASSING), None)
            found = await stream.until(lambda event: event["kind"] == "text")
            during = path.read_bytes()
            await eventually(lambda: not session.running)
            scope = session.scope_file.first
            monkeypatch.undo()
        return found, during, scope

    found, during, scope = asyncio.run(asyncio.wait_for(body(), 60))
    assert during == path.read_bytes() == before
    assert scope == f"draft:{PASSING}"
    refused = [event for event in found if event["kind"] == "refusal"]
    assert [event["message"] for event in refused] == [TOOLS_OFF] * count
    assert "approval" not in kinds(found)
    done = [event for event in found if event["kind"] == "rewrite"][-1]
    assert (done["state"], done["reply"]["words"]) == ("done", REPLY)
    assert said(found) == [_rewrite.BESIDE]
