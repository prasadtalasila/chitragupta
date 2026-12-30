import json
import os
from itertools import count

import pytest

from chitragupta.core import config, tokens
from chitragupta.core.draft import tokens_mark
from chitragupta.core.tokens import _show
from chitragupta.core.tokens._run_mark import start_line

INIT = "python -m chitragupta.draft dossier init content/drafts/x/{name} --genre survey"
MARK = "python -m chitragupta.draft tokens mark content/drafts/x/{name} --skill s"


class Session:
    def __init__(self, home):
        self.main = home / "projects" / "-x" / "cc1.jsonl"
        self.folder = self.main.with_suffix("") / "subagents"
        self.ids = count()
        self.folder.mkdir(parents=True)
        self.main.touch()

    def _file(self, who):
        return self.main if who == "main" else self.folder / f"agent-{who}.jsonl"

    def _add(self, who, row):
        with self._file(who).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")

    def spend(self, who, output):
        message = {"id": f"m{next(self.ids)}", "usage": {"output_tokens": output}}
        self._add(who, {"type": "assistant", "message": message})

    def parent(self, who, parent):
        meta = self.folder / f"agent-{who}.meta.json"
        meta.write_text(json.dumps({"parentAgentId": parent}), encoding="utf-8")

    def call(self, who, command):
        call_id = f"c{next(self.ids)}"
        part = {"type": "tool_use", "id": call_id, "name": "Bash", "input": {"command": command}}
        self._add(who, {"type": "assistant", "message": {"content": [part]}})
        return call_id

    def answer(self, who, call_id):
        part = {"type": "tool_result", "tool_use_id": call_id}
        self._add(who, {"type": "user", "message": {"content": [part]}})


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    monkeypatch.setattr(config, "DRAFTS_DIR", tmp_path / "content" / "drafts")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    for name in ("y.md", "z.md"):
        draft = config.DRAFTS_DIR / "x" / name
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("text\n", encoding="utf-8")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    return Session(tmp_path / "claude")


def _start(session, who, name="y.md"):
    call_id = session.call(who, INIT.format(name=name))
    start_line(config.DRAFTS_DIR / "x" / name, os.environ, config.PROJECT_ROOT)
    session.answer(who, call_id)


def _mark_it(session, who, name="y.md"):
    call_id = session.call(who, MARK.format(name=name))
    payload = tokens_mark.build_tokens_mark(str(config.DRAFTS_DIR / "x" / name), "s")
    session.answer(who, call_id)
    return payload


def _totals():
    payload = _show.build_tokens_show(None, "draft")
    found = {row["key"]: row["total"] for row in payload["rows"]}
    if payload["unattributed"]:
        found["unattributed"] = payload["unattributed"]["total"]
    return found


def test_a_main_agent_skill_is_charged_every_subagent_it_launched(run):
    run.spend("main", 100)
    _start(run, "main")
    run.spend("main", 50)
    for who, spent in (("w1", 30), ("w2", 20), ("w3", 7)):
        run.spend(who, spent)
    run.spend("main", 9)
    assert _mark_it(run, "main")["agent"] is None
    assert _totals() == {"x/y.md": 50 + 30 + 20 + 7 + 9, "unattributed": 100}


def test_a_skill_in_a_subagent_is_charged_its_children_two_levels_deep(run):
    run.spend("main", 100)
    run.spend("s", 10)
    _start(run, "s")
    run.parent("c1", "s")
    run.parent("c2", "c1")
    run.spend("s", 40)
    run.spend("c1", 25)
    run.spend("c2", 5)
    run.call("c2", "cat content/drafts/x/y.md")
    run.spend("main", 60)
    payload = _mark_it(run, "s")
    assert (payload["agent"], payload["own"]["output"]) == ("s", 80)
    assert _totals() == {"x/y.md": 70, "unattributed": 170}


def test_a_child_still_running_at_the_mark_goes_to_the_next_mark_of_that_subagent(run):
    run.spend("s", 10)
    _start(run, "s")
    run.parent("c", "s")
    run.spend("s", 40)
    run.spend("c", 25)
    _mark_it(run, "s")
    run.spend("c", 15)
    tokens.checkpoint("claude-code", "cc1", None, config.PROJECT_ROOT)
    assert _totals() == {"x/y.md": 65, "unattributed": 25}
    _mark_it(run, "s")
    assert _totals() == {"x/y.md": 80, "unattributed": 10}


def test_a_launched_subagent_marking_the_same_draft_is_counted_once(run):
    run.spend("main", 100)
    _start(run, "main")
    run.spend("main", 50)
    run.spend("w", 30)
    assert _mark_it(run, "w")["agent"] == "w"
    run.spend("main", 20)
    _mark_it(run, "main")
    assert _totals() == {"x/y.md": 100, "unattributed": 100}


def test_a_launched_subagent_marking_another_draft_is_not_in_the_launchers_figure(run):
    run.spend("main", 100)
    _start(run, "main")
    run.spend("main", 50)
    run.spend("w", 30)
    _mark_it(run, "w", "z.md")
    run.spend("main", 20)
    _mark_it(run, "main")
    assert _totals() == {"x/y.md": 70, "x/z.md": 30, "unattributed": 100}


def test_an_unknown_caller_overstates_the_draft_rather_than_dropping_a_subagent(run):
    run.spend("main", 100)
    run.spend("w1", 30)
    run.spend("w2", 20)
    run.call("w1", MARK.format(name="y.md"))
    run.call("w2", MARK.format(name="y.md"))
    payload = tokens_mark.build_tokens_mark(str(config.DRAFTS_DIR / "x" / "y.md"), "s")
    assert payload["agent"] is None
    assert _totals() == {"x/y.md": 150}
