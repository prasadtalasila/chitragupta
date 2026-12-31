import asyncio
import json
from pathlib import Path

import pytest

from chitragupta.core import agent_layout, webapp_runtime
from chitragupta.core.policy import several
from chitragupta.core.policy.actions import Command, Layout, ReadFile, WriteFile
from chitragupta.webapp.agent import _approval
from chitragupta.webapp.agent import _approvals as approvals_module
from chitragupta.webapp.agent import _claude_messages as cm
from chitragupta.webapp.agent import session as session_module
from chitragupta.webapp.agent.adapter import ApprovalRequest, Background, Withdrawn
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.session import Session
from chitragupta.webapp.agent.sessions import Sessions
from tests.webapp.agent.agent_app import eventually

STREAMS = Path(__file__).resolve().parents[2] / "fixtures" / "harness_payloads" / "claude_stream"
PROJECT = Path("/project")
LS = Command("ls /elsewhere")


class Scripted:
    harness = "claude"
    environment = {}
    note = None

    def __init__(self):
        self.queue = asyncio.Queue()
        self.answers = []
        self.session_id = None
        self.resume = None
        self.stops = 0
        self.idle = False

    async def start(self, resume=None):
        self.session_id = resume

    async def models(self):
        return []

    async def choose(self, choice):
        pass

    async def send(self, text):
        pass

    async def messages(self):
        try:
            while True:
                self.idle = True
                item = await self.queue.get()
                self.idle = False
                if item is None:
                    return
                if isinstance(item, Exception):
                    raise item
                yield item
        finally:
            self.idle = True

    async def answer(self, request, allow, message=""):
        self.answers.append((request.request, allow, message))

    async def interrupt(self):
        pass

    async def stop(self):
        self.stops += 1
        self.queue.put_nowait(None)

    def kill(self):
        pass


def _request(request, action=LS, tool="Bash", call=None, agent=None):
    return ApprovalRequest(request, call or f"call-{request}", agent, tool, {}, action)


def _layout(tmp_path, scopes, root=None):
    root = root or tmp_path / "project"
    return Layout(
        root=root,
        content=root / "content",
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=root / "content" / "ledger.sqlite",
        scope_dir=scopes.path,
        drafts=root / "content" / "drafts",
        dossiers=root / "content" / "dossiers",
        rendered=root / "content" / "rendered",
        review=root / "content" / "review",
        runtime_dir=webapp_runtime.folder(root),
    )


@pytest.fixture
def made(tmp_path):
    scopes = ScopeDirectory(tmp_path)
    adapter = Scripted()
    found = Session(lambda _file: adapter, scopes.new_file(), _layout(tmp_path, scopes))
    return found, adapter


async def _drained(adapter):
    await eventually(lambda: adapter.queue.empty() and adapter.idle)


def _replayed(name):
    reader, items = cm.Reader(), []
    for line in (STREAMS / name).read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record["dir"] == "recv" and isinstance(record["msg"], dict):
            kept = reader.read(record["msg"])
            items += [i for i in kept if not isinstance(i, cm.Reply | cm.Listed)]
    return items


@pytest.mark.parametrize(
    "name", ["settings_hook_trusted.jsonl", "subagent_edit.jsonl", "command_line_and_env.jsonl"]
)
def test_every_recorded_call_reaches_decide(tmp_path, monkeypatch, name):
    judged = []

    def recording(actions, scope, layout):
        judged.append(actions)
        return several.decide_all(actions, scope, layout)

    monkeypatch.setattr(approvals_module, "decide_all", recording)
    items = _replayed(name)
    requests = [item for item in items if isinstance(item, ApprovalRequest)]
    scopes = ScopeDirectory(tmp_path)
    adapter = Scripted()

    async def body():
        found = Session(lambda _f: adapter, scopes.new_file(), _layout(tmp_path, scopes, PROJECT))
        await found.start()
        for item in items:
            adapter.queue.put_nowait(item)
        await _drained(adapter)
        return found

    found = asyncio.run(body())
    assert judged == [request.actions for request in requests]
    settled = {answer[0] for answer in adapter.answers} | set(found.pending)
    assert settled == {request.request for request in requests}
    if name == "settings_hook_trusted.jsonl":
        read = next(r for r in requests if r.tool == "Read")
        assert (read.request, True, "") in adapter.answers
    assert any(request.agent for request in requests)


def test_a_failing_reader_reports_refuses_what_is_pending_and_waits_for_a_new_conversation(made):
    found, adapter = made

    async def body():
        await found.start()
        adapter.queue.put_nowait(_request("r1"))
        await _drained(adapter)
        adapter.queue.put_nowait(RuntimeError("protocol"))
        await found._reading
        failed, stops = list(found.buffer.after(0)), adapter.stops
        with pytest.raises(session_module.Busy):
            await found.prompt("again")
        found._closing = True
        with pytest.raises(session_module.Busy):
            await found.renew()
        found._closing = False
        await found.renew()
        return failed, stops

    failed, stops = asyncio.run(body())
    assert stops == 1
    assert [event["kind"] for event in failed] == ["approval", "error", "answered", "refusal"]
    assert failed[1]["fatal"] is True
    assert failed[3]["by"] == "closed"
    assert adapter.answers == [("r1", False, approvals_module.BY_CLOSED)]
    assert found._broken is False


def test_a_one_shot_entry_that_cannot_be_written_refuses(made, monkeypatch):
    found, adapter = made
    line = Command("python -m chitragupta.draft dossier snapshot notes/a.md --label x")

    def refuse(_words):
        raise PermissionError("no")

    async def body():
        await found.start()
        adapter.queue.put_nowait(_request("r1", line))
        await _drained(adapter)
        monkeypatch.setattr(found.scope_file, "add_once", refuse)
        return await found.answer("r1", "once")

    assert asyncio.run(body()) == "deny"
    refusal = found.buffer.after(0)[-1]
    assert (refusal["kind"], refusal["reason"], refusal["by"]) == ("refusal", "error", "policy")
    assert adapter.answers == [("r1", False, approvals_module.UNJUDGED)]


def test_a_call_arriving_while_the_session_closes_is_refused(made):
    found, adapter = made

    async def body():
        await found.start()
        found._closing = True
        adapter.queue.put_nowait(_request("r1", ReadFile("content/a.md"), "Read"))
        await _drained(adapter)

    asyncio.run(body())
    assert adapter.answers == [("r1", False, approvals_module.BY_CLOSED)]
    assert found.buffer.after(0)[-1]["by"] == "closed"


def test_a_withdrawn_request_that_is_not_pending_is_ignored(made):
    found, adapter = made

    async def body():
        await found.start()
        adapter.queue.put_nowait(Withdrawn("nobody"))
        await _drained(adapter)

    asyncio.run(body())
    assert found.buffer.after(0) == []


def test_closing_mid_call_removes_its_one_shot_entry_once_however_often_called(made):
    found, adapter = made
    line = Command("python -m chitragupta.draft dossier snapshot notes/a.md --label x")

    async def body():
        found.attach()
        await found.start()
        adapter.queue.put_nowait(_request("r1", line))
        await _drained(adapter)
        await found.answer("r1", "once")
        entries = list(found.scope_file.scope.once)
        await asyncio.gather(found.close("server_stopping"), found.close())
        return entries

    entries = asyncio.run(body())
    assert len(entries) == 1
    assert adapter.stops == 1
    assert found._turns.approvals._once == {}
    assert not found.scope_file.path.exists()


@pytest.mark.parametrize(
    "ending",
    [
        {
            "kind": "result",
            "agent": None,
            "call": "c1",
            "ok": True,
            "output": "",
            "truncated": False,
        },
        {"kind": "turn_end", "agent": None, "stop": "done", "session_id": None, "resume": None},
    ],
)
def test_two_once_answers_under_one_call_both_go_when_the_call_ends(made, ending):
    found, adapter = made
    line = Command("python -m chitragupta.draft dossier snapshot notes/a.md --label x")

    async def body():
        await found.start()
        for name in ("r1", "r2"):
            adapter.queue.put_nowait(_request(name, line, call="c1"))
            await _drained(adapter)
            await found.answer(name, "once")
        held = len(found.scope_file.scope.once)
        adapter.queue.put_nowait(ending)
        await _drained(adapter)
        return held

    assert asyncio.run(body()) == 2
    assert found.scope_file.scope.once == ()
    assert found.scope_file.path.read_text(encoding="utf-8") == "read\n"
    assert found._turns.approvals._once == {}


def test_two_once_answers_under_one_call_both_go_when_the_conversation_ends(made):
    found, adapter = made
    line = Command("python -m chitragupta.draft dossier snapshot notes/a.md --label x")

    async def body():
        await found.start()
        for name in ("r1", "r2"):
            adapter.queue.put_nowait(_request(name, line, call="c1"))
            await _drained(adapter)
            await found.answer(name, "once")
        await found.renew()

    asyncio.run(body())
    assert found.scope_file.scope.once == ()
    assert found._turns.approvals._once == {}


def test_a_held_grant_answers_a_plain_chitragupta_line_with_a_one_shot_entry(made):
    found, adapter = made
    line = Command("python -m chitragupta.draft dossier snapshot notes/a.md --label x")

    async def body():
        await found.start()
        adapter.queue.put_nowait(_request("r1", line))
        await _drained(adapter)
        await found.answer("r1", "conversation")
        adapter.queue.put_nowait(_request("r2", line))
        await _drained(adapter)
        return len(found.scope_file.scope.once)

    assert asyncio.run(body()) == 2
    assert [answer[:2] for answer in adapter.answers] == [("r1", True), ("r2", True)]
    assert [event["kind"] for event in found.buffer.after(0)] == ["approval", "answered"]


@pytest.mark.parametrize(
    "line",
    [
        "ls papers",
        "python -m json.tool x",
        "python -m",
        "python3 -m chitragupta.draft x",
        "python -P -m json.tool x",
        "python -I -m chitragupta.draft x",
    ],
)
def test_only_a_plain_chitragupta_line_gets_a_one_shot_entry(line):
    assert _approval.once_words(_request("r", Command(line))) is None


def test_a_dash_p_line_gets_a_one_shot_entry_with_its_flag():
    line = Command("python -P -m chitragupta.draft dossier snapshot a.md")
    words = ("-P", "-m", "chitragupta.draft", "dossier", "snapshot", "a.md")
    assert _approval.once_words(_request("r", line)) == words


def test_the_expiry_of_a_replaced_session_leaves_the_new_one(tmp_path):
    scopes = ScopeDirectory(tmp_path)
    adapters = []

    def spawn(_file):
        adapters.append(Scripted())
        return adapters[-1]

    async def body():
        gate = asyncio.Event()

        async def sleep(_seconds):
            await gate.wait()

        sessions = Sessions(spawn, scopes, _layout(tmp_path, scopes), sleep=sleep)
        first = await sessions.attach("t")
        sessions.detached("t", first)
        await asyncio.sleep(0)
        old = sessions.session("t")
        sessions._tabs["t"] = replacement = Session(spawn, scopes.new_file(), old.layout)
        gate.set()
        await eventually(lambda: old.stopped)
        sessions.kill_all()
        return sessions, replacement

    sessions, replacement = asyncio.run(body())
    assert sessions.session("t") is replacement


def test_a_turn_end_removes_every_one_shot_entry_left(made):
    found, adapter = made
    line = Command("python -m chitragupta.draft dossier snapshot notes/a.md --label x")

    async def body():
        await found.start()
        adapter.queue.put_nowait(_request("r1", line))
        await _drained(adapter)
        await found.answer("r1", "once")
        before = len(found.scope_file.scope.once)
        end = {"kind": "turn_end", "seq": 0, "agent": None, "stop": "done", "session_id": None}
        adapter.queue.put_nowait(end)
        await _drained(adapter)
        return before

    assert asyncio.run(body()) == 1
    assert found.scope_file.text == "read\n"


def test_kill_all_kills_every_process_the_sessions_started(tmp_path):
    scopes = ScopeDirectory(tmp_path)
    killed = []

    class Killable(Scripted):
        def kill(self):
            killed.append(self)

    async def body():
        sessions = Sessions(lambda _f: Killable(), scopes, _layout(tmp_path, scopes))
        await sessions.attach("a")
        await sessions.attach("b")
        sessions.kill_all()
        await sessions.stop_all()

    asyncio.run(body())
    assert len(killed) == 2


def test_a_scope_file_that_cannot_be_deleted_does_not_stop_the_close(made, monkeypatch):
    found, adapter = made

    def refuse():
        raise PermissionError("held open")

    async def body():
        await found.start()
        monkeypatch.setattr(found.scope_file, "delete", refuse)
        await found.close()

    asyncio.run(body())
    assert found.stopped and adapter.stops == 1


def test_the_layout_denies_every_codex_home_of_the_person(tmp_path, monkeypatch):
    home = tmp_path / "person"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    found = agent_layout.layout(tmp_path / "project", tmp_path / "scopes")
    assert (found.home, found.codex_dirs, found.codex_home) == (home, (home / ".codex",), None)
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "elsewhere"))
    webapp_home = tmp_path / "elsewhere" / "chitragupta-webapp" / "0123456789abcdef"
    found = agent_layout.layout(tmp_path / "project", tmp_path / "scopes", webapp_home)
    assert found.codex_dirs == (home / ".codex", tmp_path / "elsewhere")
    assert found.codex_home == webapp_home


def test_the_layout_names_the_opencode_home_when_given(tmp_path):
    root, scopes = tmp_path / "project", tmp_path / "scopes"
    assert agent_layout.layout(root, scopes).opencode_home is None
    home = tmp_path / "share" / "opencode" / "chitragupta-webapp"
    assert agent_layout.layout(root, scopes, opencode_home=home).opencode_home == home


def _patch(request, *paths):
    actions = tuple(WriteFile(path) for path in paths)
    return ApprovalRequest(request, f"call-{request}", None, "apply_patch", {}, actions[0], actions)


def test_a_request_with_one_action_carries_it_as_its_actions():
    assert _request("r1").actions == (LS,)


def test_a_patch_over_two_files_asks_once_and_a_conversation_answer_holds_both(made):
    found, adapter = made
    first, second = "content/drafts/a.md", "content/drafts/b.md"

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", first, second))
        await _drained(adapter)
        card = found.buffer.after(0)[-1]
        assert await found.answer("r1", "conversation") == "allow"
        adapter.queue.put_nowait(_patch("r2", second, first))
        adapter.queue.put_nowait(_patch("r3", second))
        adapter.queue.put_nowait(_patch("r4", first, "content/drafts/c.md"))
        await _drained(adapter)
        return card

    card = asyncio.run(body())
    assert card["subject"] == f"{first}, {second}"
    assert card["answers"] == ["once", "conversation", "deny"]
    assert "content/drafts/a.md" in card["card"] and "content/drafts/b.md" in card["card"]
    assert [a[:2] for a in adapter.answers] == [("r1", True), ("r2", True), ("r3", True)]
    assert list(found.pending) == ["r4"]


def test_a_patch_with_one_denied_file_is_refused_whole(made):
    found, adapter = made

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", "content/drafts/a.md", "papers/x.pdf"))
        await _drained(adapter)

    asyncio.run(body())
    assert adapter.answers[0][:2] == ("r1", False)
    assert found.buffer.after(0)[-1]["reason"] == "protected"


def test_a_request_withdrawn_by_policy_is_refused_with_its_own_message(made):
    found, adapter = made

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", "content/drafts/a.md"))
        await _drained(adapter)
        adapter.queue.put_nowait(Withdrawn("r1", "policy"))
        await _drained(adapter)

    asyncio.run(body())
    answered, refusal = found.buffer.after(0)[-2:]
    assert (answered["kind"], answered["verdict"]) == ("answered", "deny")
    assert (refusal["by"], refusal["message"]) == ("policy", approvals_module.BY_CHANGED)
    assert adapter.answers == []


def test_a_held_grant_never_covers_a_sign_off_joined_to_its_write(made):
    found, adapter = made
    sign = Command("python -m chitragupta.draft spec sign dt --by Ann")
    draft = "content/drafts/a.md"
    joined = (WriteFile(draft), sign)

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", draft))
        await _drained(adapter)
        await found.answer("r1", "conversation")
        for name, actions in (("r2", joined), ("r3", joined[::-1])):
            request = ApprovalRequest(name, name, None, "apply_patch", {}, actions[0], actions)
            adapter.queue.put_nowait(request)
        await _drained(adapter)

    asyncio.run(body())
    assert [a[:2] for a in adapter.answers] == [("r1", True), ("r2", False), ("r3", False)]
    assert found.pending == {}
    assert [e["reason"] for e in found.buffer.after(0) if e["kind"] == "refusal"] == [
        "sign_off"
    ] * 2


def test_the_session_event_and_each_turn_end_carry_the_resume_command(made):
    found, adapter = made

    async def body():
        await found.start()
        before = found.session_event()
        adapter.session_id, adapter.resume = "abc", "claude --resume abc"
        end = {"kind": "turn_end", "seq": 0, "agent": None, "stop": "done", "session_id": "abc"}
        adapter.queue.put_nowait(end)
        await _drained(adapter)
        return before, found.session_event()

    before, after = asyncio.run(body())
    assert before["resume"] is None
    assert after["resume"] == "claude --resume abc"
    assert found.buffer.after(0)[-1]["resume"] == "claude --resume abc"


def test_a_file_inside_the_root_is_named_from_it_on_the_card_and_the_refusal(made, tmp_path):
    found, adapter = made
    root = tmp_path / "project"
    inside, outside = root / "content" / "drafts" / "a.md", tmp_path / "elsewhere.md"

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", str(inside), str(outside)))
        await _drained(adapter)
        card = found.buffer.after(0)[-1]
        await found.answer("r1", "deny")
        return card, found.buffer.after(0)[-1]

    card, refused = asyncio.run(body())
    assert card["subject"] == f"content/drafts/a.md, {outside}"
    assert refused["kind"] == "refusal" and refused["subject"] == card["subject"]


def test_a_fatal_error_ends_the_turn_without_a_resume_command(made):
    found, adapter = made

    async def body():
        await found.start()
        await found.prompt("go")
        adapter.resume = "claude --resume abc"
        fatal = {"kind": "error", "seq": 0, "agent": None, "message": "gone", "fatal": True}
        adapter.queue.put_nowait(fatal)
        await _drained(adapter)

    asyncio.run(body())
    assert found.running is False
    assert "resume" not in found.buffer.after(0)[-1]


def test_while_the_adapter_starts_the_session_says_so_and_refuses_a_prompt(made):
    found, adapter = made
    subscriber = found.attach()

    async def body():
        adapter.note = "Starting the agent."
        await found.start()
        starting = found.session_event()
        with pytest.raises(session_module.Starting):
            await found.prompt("hello")
        adapter.note, adapter.session_id = None, "abc"
        adapter.queue.put_nowait({"kind": "session", "seq": 0, "agent": None})
        await _drained(adapter)
        return starting, [await subscriber.get() for _ in range(2)]

    starting, (first, ready) = asyncio.run(body())
    assert (starting["state"], starting["note"]) == ("starting", "Starting the agent.")
    assert first["kind"] == "session" and first["state"] == "idle"
    assert (ready["kind"], ready["state"], ready["session_id"]) == ("session", "idle", "abc")
    assert "note" not in ready
    assert ready["seq"] > first["seq"]
    assert found.buffer.after(0) == []
    assert found.turn == 0
    assert issubclass(session_module.Starting, session_module.Busy)


def test_the_layout_denies_the_persons_opencode_directories_for_every_harness(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    found = agent_layout.layout(tmp_path / "project", tmp_path / "scopes")
    assert found.opencode_dirs == (tmp_path / "data" / "opencode", tmp_path / "config" / "opencode")


TURN_END = {"kind": "turn_end", "agent": None, "stop": "done", "session_id": None}


def test_a_turn_a_waiting_card_and_a_background_subagent_each_keep_the_session_working(made):
    found, adapter = made

    async def body():
        await found.start()
        seen = [found.working]
        await found.prompt("go")
        seen.append(found.working)
        adapter.queue.put_nowait(Background(("t1",)))
        adapter.queue.put_nowait(dict(TURN_END))
        await _drained(adapter)
        seen.append((found.running, found.working))
        adapter.queue.put_nowait(Background(()))
        await _drained(adapter)
        seen.append(found.working)
        adapter.queue.put_nowait(_request("r1", agent="t2"))
        await _drained(adapter)
        seen.append(found.working)
        await found.answer("r1", "deny")
        seen.append(found.working)
        return seen

    assert asyncio.run(body()) == [False, True, (False, True), False, True, False]


def test_a_crashed_reader_stops_the_agent_before_its_background_subagent_stops_counting(made):
    found, adapter = made
    stopping = []
    stop = adapter.stop

    async def recorded():
        stopping.append(found.working)
        await stop()

    adapter.stop = recorded

    async def body():
        await found.start()
        adapter.queue.put_nowait(Background(("t1",)))
        adapter.queue.put_nowait(RuntimeError("protocol"))
        await found._reading
        return found.working

    assert asyncio.run(body()) is False
    assert stopping == [True]
    assert adapter.stops == 1


def test_a_send_that_fails_ends_the_turn(made):
    session, adapter = made
    sent = []

    async def fails(_text):
        raise OSError("gone")

    async def goes(text):
        sent.append(text)

    async def run():
        await session.start()
        live = session.attach()
        adapter.send = fails
        with pytest.raises(OSError):
            await session.prompt("one")
        running = session.running
        found = []
        while not live._queue.empty():
            found.append(live._queue.get_nowait())
        adapter.send = goes
        await session.prompt("two")
        await session.close()
        return running, found

    running, found = asyncio.run(run())
    assert running is False and sent == ["two"]
    ends = [event for event in found if event["kind"] in ("error", "turn_end")]
    assert [event["kind"] for event in ends] == ["error", "turn_end"]
    assert ends[0]["message"] == "The prompt could not be sent to the agent (OSError)."
    assert (ends[0]["fatal"], ends[1]["stop"]) == (False, "error")


def test_a_cancelled_send_keeps_the_turn(made):
    session, adapter = made

    async def cancelled(_text):
        raise asyncio.CancelledError

    async def run():
        await session.start()
        adapter.send = cancelled
        with pytest.raises(asyncio.CancelledError):
            await session.prompt("one")
        running = session.running
        await session.close()
        return running

    assert asyncio.run(run()) is True


MARKED = Command('python -m chitragupta.draft retrieve search "x\u201d; ls; \u201cy"')


@pytest.mark.parametrize(
    ("harness", "asks"), [("claude", False), ("codex", True), ("opencode", True)]
)
def test_a_line_powershell_reads_otherwise_is_shown_to_the_person(made, harness, asks):
    found, adapter = made
    adapter.harness = harness

    async def body():
        await found.start()
        adapter.queue.put_nowait(_request("r1", MARKED))
        await _drained(adapter)

    asyncio.run(body())
    assert ("r1" in found.pending) is asks
    assert adapter.answers == ([] if asks else [("r1", True, "")])
