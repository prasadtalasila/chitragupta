import asyncio
import shutil

import pytest

from chitragupta.core import config
from tests.conftest import REPO_ROOT
from tests.webapp.agent.agent_app import answer, make_agent, opened, prompt, served, steps

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
SIGN = "python -m chitragupta.draft spec sign content/drafts/twin-basics --by Ana"
MASKED = ("call", "request", "session_id", "resume", "harness", "tool")


def _line(harness, line):
    if harness == "claude":
        return {"tool": "Bash", "input": {"command": line, "description": "d"}}
    return {"command": line}


def _write(harness, root, relative):
    if harness == "claude":
        path = str(root / relative)
        return {"tool": "Write", "input": {"file_path": path, "content": "patched\n"}}
    return {"patch": [relative]}


SCENARIOS = {
    "a streamed reply": (lambda h, r: [{"text": "one two three", "chunks": 3}], []),
    "a call that asks, answered once": (
        lambda h, r: [_line(h, "ls papers"), {"text": "listed"}],
        ["once"],
    ),
    "an always-denied line": (
        lambda h, r: [_line(h, "cat ~/.codex/auth.json"), {"text": "refused"}],
        [],
    ),
    "a sign-off card, answered once": (lambda h, r: [_line(h, SIGN), {"text": "signed"}], ["once"]),
    "a write that asks, denied": (
        lambda h, r: [_write(h, r, "content/drafts/new-chapter.md"), {"text": "not written"}],
        ["deny"],
    ),
}


def _masked(event):
    found = {key: ("*" if key in MASKED else value) for key, value in event.items()}
    if event["kind"] == "result" and event["ok"]:
        found["output"] = "*"
    if event["kind"] == "prompt":
        found["text"] = "*"
    return found


def _stream(tmp_path, app_dir, monkeypatch, harness, scenario):
    root = tmp_path / harness / "sample"
    shutil.copytree(SAMPLE, root)
    monkeypatch.setattr(config, "DRAFTS_DIR", root / "content" / "drafts")
    monkeypatch.setattr(config, "SPECS_DIR", root / "content" / "specs")
    agent = make_agent(tmp_path / harness, root, app_dir, monkeypatch, harness=harness)
    made, answers = SCENARIOS[scenario]

    async def body():
        async with served(agent) as client, opened(client) as stream:
            found = [await stream.next()]
            await prompt(client, steps(*made(harness, root)))
            left = list(answers)
            while True:
                event = await stream.next()
                found.append(event)
                if event["kind"] == "approval":
                    await answer(client, event["request"], left.pop(0))
                if event["kind"] == "turn_end":
                    return found, left

    found, left = asyncio.run(body())
    assert left == []
    assert not (root / "content" / "drafts" / "new-chapter.md").exists()
    return found


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_claude_code_and_codex_give_the_page_one_event_stream(
    tmp_path, app_dir, monkeypatch, scenario
):
    claude = _stream(tmp_path, app_dir, monkeypatch, "claude", scenario)
    codex = _stream(tmp_path, app_dir, monkeypatch, "codex", scenario)
    assert [_masked(e) for e in codex] == [_masked(e) for e in claude]
    assert {e["harness"] for e in claude if e["kind"] == "session"} == {"claude"}
    assert {e["harness"] for e in codex if e["kind"] == "session"} == {"codex"}
    assert claude[-1]["resume"].startswith("claude --resume ")
    assert " codex resume " in codex[-1]["resume"]
