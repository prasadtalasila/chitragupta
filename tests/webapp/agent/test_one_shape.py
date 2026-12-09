import asyncio
import json
import shutil
from pathlib import Path

import pytest

from chitragupta.core import config
from tests.conftest import REPO_ROOT
from tests.webapp.agent.agent_app import answer, make_agent, opened, prompt, served, steps
from tests.webapp.agent.bound_app import PASSING, bound_agent, choose, collect, seen

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
SIGN = "python -m chitragupta.draft spec sign content/drafts/twin-basics --by Ana"
MASKED = ("call", "request", "session_id", "resume", "harness", "tool")


def _line(harness, line):
    if harness == "claude":
        return {"tool": "Bash", "input": {"command": line, "description": "d"}}
    if harness == "opencode":
        return {"tool": "bash", "input": {"command": line, "description": "d"}}
    return {"command": line}


def _write(harness, root, relative):
    path = str(root / relative)
    if harness == "claude":
        return {"tool": "Write", "input": {"file_path": path, "content": "patched\n"}}
    if harness == "opencode":
        return {"tool": "write", "input": {"filePath": path, "content": "patched\n"}}
    return {"patch": [relative]}


SCENARIOS = {
    "a streamed reply": (lambda h, r: [{"text": "one two three", "chunks": 3}], []),
    "a call that asks, answered once": (
        lambda h, r: [_line(h, "ls /elsewhere"), {"text": "listed"}],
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
    if event.get("binding"):
        found["binding"] = {**event["binding"], "snapshot": "*"}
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
            if found[0]["state"] == "starting":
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

    found, left = asyncio.run(asyncio.wait_for(body(), 60))
    assert left == []
    first = found[0]["seq"]
    assert not (root / "content" / "drafts" / "new-chapter.md").exists()
    return [{**event, "seq": event["seq"] - first + 1} for event in found]


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_claude_code_codex_and_opencode_give_the_page_one_event_stream(
    tmp_path, app_dir, monkeypatch, scenario
):
    claude = _stream(tmp_path, app_dir, monkeypatch, "claude", scenario)
    codex = _stream(tmp_path, app_dir, monkeypatch, "codex", scenario)
    opencode = _stream(tmp_path, app_dir, monkeypatch, "opencode", scenario)
    assert [_masked(e) for e in codex] == [_masked(e) for e in claude]
    assert [_masked(e) for e in opencode] == [_masked(e) for e in claude]
    for name, found in (("claude", claude), ("codex", codex), ("opencode", opencode)):
        assert {e["harness"] for e in found if e["kind"] == "session"} == {name}
    assert claude[-1]["resume"].startswith("claude --resume ")
    assert " codex resume " in codex[-1]["resume"]
    assert " opencode --session " in opencode[-1]["resume"]


def _draft_write(harness, root):
    written = _write(harness, root, PASSING)
    applied = {**written, "apply": True} if harness != "codex" else written
    return [applied, {"text": "written"}]


def _bind_from_a_write(harness, root):
    return _draft_write(harness, root), ["draft"], 2


def _a_bound_drafts_patch(harness, root):
    return _draft_write(harness, root), [], 1


DRAFT_SCENARIOS = {
    "a for this draft bind from a write": (_bind_from_a_write, False),
    "a bound draft's patch gives one gate event": (_a_bound_drafts_patch, True),
}


def _isolated(tmp_path):
    return {
        name: value.relative_to(tmp_path)
        for name, value in vars(config).items()
        if isinstance(value, Path) and value.is_relative_to(tmp_path)
    }


def _bound_stream(tmp_path, app_dir, monkeypatch, harness, scenario, isolated):
    for name, relative in isolated.items():
        monkeypatch.setattr(config, name, tmp_path / harness / relative)
    root = tmp_path / harness
    agent = bound_agent(root, app_dir, monkeypatch, harness=harness)
    made, bound_first = DRAFT_SCENARIOS[scenario]
    items, answers, gated = made(harness, root)

    async def body():
        async with served(agent) as client, opened(client) as stream:
            found = [await stream.next()]
            if found[0]["state"] == "starting":
                found = [await stream.next()]
            if bound_first:
                await choose(client, PASSING)
                found += await collect(stream, seen(("gate", 1)))
            await prompt(client, steps(*items))
            left = list(answers)
            while "turn_end" not in [e["kind"] for e in found]:
                event = await stream.next()
                found.append(event)
                if event["kind"] == "approval":
                    await answer(client, event["request"], left.pop(0))
            done = seen(("gate", gated + bound_first))
            found += await collect(stream, lambda more: done(found + more))
        return found, left

    found, left = asyncio.run(asyncio.wait_for(body(), 60))
    assert left == []
    assert (root / PASSING).read_text(encoding="utf-8") == "patched\n"
    assert {f["path"] for e in found for f in e.get("files", [])} == {PASSING}
    first = found[0]["seq"]
    return [{**event, "seq": event["seq"] - first + 1} for event in found]


@pytest.mark.parametrize("scenario", sorted(DRAFT_SCENARIOS))
def test_every_harness_gives_the_bound_draft_one_event_stream(
    isolated_config, tmp_path, app_dir, monkeypatch, scenario
):
    isolated = _isolated(tmp_path)
    claude = _bound_stream(tmp_path, app_dir, monkeypatch, "claude", scenario, isolated)
    codex = _bound_stream(tmp_path, app_dir, monkeypatch, "codex", scenario, isolated)
    opencode = _bound_stream(tmp_path, app_dir, monkeypatch, "opencode", scenario, isolated)

    def shown(events, gates):
        return [_masked(e) for e in events if (e["kind"] == "gate") == gates]

    assert shown(codex, False) == shown(claude, False)
    assert shown(codex, True) == shown(claude, True)
    assert shown(opencode, False) == shown(claude, False)
    assert shown(opencode, True) == shown(claude, True)
    gates = [(e["trigger"], e["ok"]) for e in claude if e["kind"] == "gate"]
    approvals = [e for e in claude if e["kind"] == "approval"]
    if approvals:
        (asked,) = approvals
        assert (asked["reason"], asked["bind"]) == ("first_write", PASSING)
        assert "draft" in asked["answers"]
        assert gates[0][0] == "bind" and gates[1][0] == "call"
    else:
        assert [trigger for trigger, _ in gates] == ["bind", "call"]
    answered = (tmp_path / "codex" / "state" / "answers.jsonl").read_text(encoding="utf-8")
    assert [json.loads(line)["result"] for line in answered.splitlines()] == [
        {"decision": "accept"}
    ]
