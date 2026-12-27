import asyncio
import os
from pathlib import Path

import pytest

from chitragupta.core.refusals import NotFound
from chitragupta.webapp.agent import draft_watch
from chitragupta.webapp.agent.draft_watch import DraftWatch
from tests.webapp.agent.agent_app import eventually
from tests.webapp.agent.streaming import Clock

PASS = {"verdict": 0, "ok": True, "files": [], "problem": None, "notes": []}


class Gate:
    def __init__(self):
        self.runs = 0
        self.release = asyncio.Event()
        self.release.set()

    async def __call__(self):
        self.runs += 1
        await self.release.wait()
        return PASS


class Stat:
    def __init__(self):
        self.calls = 0

    def __call__(self, path):
        self.calls += 1
        return os.stat(path)


def _watch(path, gate, reported, **extra):
    def report(trigger, call, outcome):
        reported.append((trigger, call, outcome["ok"]))

    return DraftWatch(path, gate, report, **extra)


def test_a_burst_of_edits_while_a_gate_runs_costs_one_more_gate_named_by_the_first(tmp_path):
    draft = tmp_path / "a.md"
    draft.write_text("0", encoding="utf-8")
    gate, reported = Gate(), []

    async def body():
        watch = _watch(draft, gate, reported, sleep=Clock().sleep)
        gate.release.clear()
        watch.start("bind")
        for n in range(1, 6):
            draft.write_text(str(n) * n, encoding="utf-8")
            watch.check("call", f"c{n}")
        gate.release.set()
        await eventually(lambda: len(reported) == 2)
        watch.check("poll")
        await asyncio.sleep(0.05)
        await watch.stop()

    asyncio.run(body())
    assert gate.runs == 2
    assert reported == [("bind", None, True), ("call", "c1", True)]


def test_an_unchanged_stat_reads_nothing_and_identical_bytes_are_not_gated_again(tmp_path):
    draft = tmp_path / "a.md"
    draft.write_text("same", encoding="utf-8")
    gate, reported, stat = Gate(), [], Stat()

    async def body():
        watch = _watch(draft, gate, reported, stat=stat, sleep=Clock().sleep)
        watch.start("bind")
        await eventually(lambda: reported)
        watch.check("poll")
        os.utime(draft, ns=(1, 1))
        watch.check("poll")
        await asyncio.sleep(0.05)
        await watch.stop()

    asyncio.run(body())
    assert gate.runs == 1 and stat.calls == 3


def test_a_missing_draft_is_not_gated_until_it_appears_on_the_poll(tmp_path):
    draft = tmp_path / "new.md"
    gate, reported, clock = Gate(), [], Clock()

    async def body():
        watch = _watch(draft, gate, reported, sleep=clock.sleep, interval=2)
        watch.start("bind")
        await eventually(lambda: clock._waiting)
        clock.advance(2)
        await asyncio.sleep(0.05)
        draft.write_text("x", encoding="utf-8")
        await eventually(lambda: clock._waiting)
        clock.advance(2)
        await eventually(lambda: reported)
        await watch.stop()
        await watch.stop()

    asyncio.run(body())
    assert reported == [("poll", None, True)]


def test_a_gate_that_cannot_run_is_reported_as_a_failure(tmp_path):
    draft = tmp_path / "a.md"
    draft.write_text("x", encoding="utf-8")
    reported = []

    async def broken():
        raise RuntimeError("no thread")

    async def body():
        watch = _watch(draft, broken, reported, sleep=Clock().sleep)
        watch.start("bind")
        await eventually(lambda: reported)
        await watch.stop()

    asyncio.run(body())
    assert reported == [("bind", None, False)]
    outcome = draft_watch.unrun(RuntimeError("no thread"))
    assert (
        outcome["problem"] == "The webapp could not check the citations (RuntimeError: no thread)."
    )


def test_the_gate_reports_a_refusal_as_a_failure_with_its_message(monkeypatch):
    def refused(paths, write_scope=None):
        exc = NotFound(f"No such file: {paths[0]}")
        exc.exit_code, exc.notes = 2, ("a note",)
        raise exc

    monkeypatch.setattr(draft_watch, "build_gate", refused)
    root = Path("/project")
    outcome = draft_watch.gate(root, "content/drafts/a.md")
    assert outcome == {
        "verdict": 2,
        "ok": False,
        "files": [],
        "problem": f"No such file: {root / 'content' / 'drafts' / 'a.md'}",
        "notes": ["a note"],
    }


@pytest.mark.parametrize("ok, verdict", [(True, 0), (False, 1)])
def test_the_gate_reports_the_verdict_and_files_relative_to_the_root(monkeypatch, ok, verdict):
    root = Path("/project")
    file = {"ok": ok, "citations": 0, "unknown": [], "outside": None}

    def built(paths, write_scope=None):
        return {"files": [{"path": paths[0], **file}], "problem": None, "notes": ["n"]}

    monkeypatch.setattr(draft_watch, "build_gate", built)
    outcome = draft_watch.gate(root, "content/drafts/a.md")
    assert (outcome["ok"], outcome["verdict"], outcome["files"], outcome["notes"]) == (
        ok,
        verdict,
        [{"path": "content/drafts/a.md", **file}],
        ["n"],
    )
