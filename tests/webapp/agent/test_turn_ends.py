import asyncio

import pytest

from chitragupta.core.draft.dossier._runs import mark_run
from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.webapp.agent import _rewrite
from chitragupta.webapp.agent._session_kit import Busy, NoRequest, SummaryRuns
from chitragupta.webapp.agent.adapter import Background, Unprompted
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.session import Session
from tests.webapp.agent.agent_app import eventually, loop_idle
from tests.webapp.agent.rewrite_kit import REPLY, Kit, end, new, said, text
from tests.webapp.agent.test_judging_off_loop import _Held
from tests.webapp.agent.test_session import (
    Scripted,
    _drained,
    _layout,
    _patch,
    _request,
    made,  # noqa: F401
)
from tests.webapp.agent.test_session_tokens import Recorder, _made
from tests.webapp.agent.test_summary import QUERY, SHOWN, play
from tests.webapp.authored import SURVEY
from tests.webapp.conftest import project  # noqa: F401

FATAL = {"kind": "error", "agent": None, "message": "gone", "fatal": True}
SNAPSHOT = Command("python -m chitragupta.draft dossier snapshot notes/a.md --label x")

pytestmark = pytest.mark.usefixtures("project")


@pytest.fixture
def kit(made):  # noqa: F811
    return Kit(*made)


class Renewable(Kit):
    def __init__(self, tmp_path, monkeypatch):
        scopes = ScopeDirectory(tmp_path)
        self.gates, self.adapter = [], Scripted()
        layout = _layout(tmp_path, scopes)
        session = Session(lambda _file: self.adapter, scopes.new_file(), layout)
        super().__init__(session, self.adapter)
        monkeypatch.setattr(session.models, "settle", self._settle)

    async def _settle(self, *_args, **_kwargs):
        gate = asyncio.Event()
        self.gates.append(gate)
        await gate.wait()

    async def waiting(self, ask):
        task = asyncio.create_task(ask)
        before = len(self.gates)
        await eventually(lambda: len(self.gates) > before)
        return task

    async def renew(self):
        self.adapter = Scripted()
        await self.session.renew()

    async def fails(self, task, gate):
        self.gates[gate].set()
        with pytest.raises(Busy):
            await task


@pytest.fixture
def renewable(tmp_path, monkeypatch):
    return Renewable(tmp_path, monkeypatch)


def _reasons(kit):
    return {request: allowed for request, allowed, _message in kit.adapter.answers}


def _kinds(events, *wanted):
    return [event["kind"] for event in events if event["kind"] in wanted]


def test_an_old_prompt_that_fails_late_leaves_the_new_conversations_turn_running(renewable):
    async def body(kit):
        await kit.open()
        old = await kit.waiting(kit.session.prompt("old"))
        await kit.renew()
        fresh = await kit.waiting(kit.session.prompt("fresh"))
        await kit.fails(old, 0)
        running = kit.session.running
        kit.gates[1].set()
        await fresh
        return running

    assert play(renewable, body) is True


def test_an_old_prompt_that_fails_late_leaves_the_new_rewrite_without_tools(renewable):
    async def body(kit):
        await kit.open()
        old = await kit.waiting(kit.session.prompt("old"))
        await kit.renew()
        fresh = await kit.waiting(kit.session.rewrite(new(), None))
        await kit.fails(old, 0)
        kit.session.scope_file.bind(SURVEY)
        await kit.say(_patch("early", SURVEY))
        kit.gates[1].set()
        await fresh

    play(renewable, body)
    assert _reasons(renewable) == {"early": False}


def test_a_new_conversation_has_its_tools_while_an_old_rewrite_still_waits(renewable):
    async def body(kit):
        await kit.open()
        old = await kit.waiting(kit.session.rewrite(new(), None))
        await kit.renew()
        kit.session.scope_file.bind(SURVEY)
        await kit.say(_patch("early", SURVEY))
        await kit.fails(old, 0)

    play(renewable, body)
    assert _reasons(renewable) == {"early": True}


def test_a_conversation_closed_while_choosing_writes_no_start(tmp_path, monkeypatch):
    run = Recorder()
    found, adapter, _ = _made(tmp_path, run=run)
    gate = asyncio.Event()

    async def settle(*_args, **_kwargs):
        await gate.wait()

    monkeypatch.setattr(found.models, "settle", settle)

    async def body():
        await found.start()
        asked = asyncio.create_task(found.prompt("go"))
        await loop_idle()
        await found.close()
        gate.set()
        with pytest.raises(Busy):
            await asked

    asyncio.run(body())
    assert run.starts == []


def test_the_end_waits_for_the_journal_to_close_the_run(tmp_path):
    gate, phases = asyncio.Event(), []

    async def run(fn, *args):
        if fn is mark_run:
            if args[1] == "end":
                await gate.wait()
            phases.append(args[1])

    found, adapter, _ = _made(tmp_path, run=run)

    async def body():
        await found.start()
        await found.prompt("go")
        adapter.queue.put_nowait(end())
        await _drained(adapter)
        closing = asyncio.create_task(found.close())
        await loop_idle()
        early = closing.done(), list(phases)
        gate.set()
        await closing
        return early

    assert asyncio.run(body()) == (False, ["start"])
    assert phases == ["start", "end"]


def test_no_subagent_counts_once_the_conversation_has_ended(kit):
    async def body(kit):
        await kit.open()
        await kit.say(Background(("t1",)))
        working = kit.session.working
        await kit.session.renew()
        return working, kit.session.working

    assert play(kit, body) == (True, False)


@pytest.mark.parametrize("kind", ["summary", "rewrite"])
def test_a_crash_tells_the_outcome_before_it_refuses_the_cards(kit, kind):
    async def body(kit):
        await kit.open()
        await kit.session.prompt("start one")
        await kit.say(Background(("old",)), end())
        if kind == "summary":
            await kit.session.summarise(QUERY, "keyword", SHOWN, None)
        else:
            await kit.session.rewrite(new(), None)
        await kit.say(_request("r1", agent="old"))
        kit.seen()
        kit.adapter.queue.put_nowait(RuntimeError("protocol"))
        await eventually(lambda: kit.adapter.stops)
        return kit.seen()

    found = play(kit, body)
    assert _kinds(found, "error", kind, "answered", "refusal") == [
        "error",
        kind,
        "answered",
        "refusal",
    ]


def test_a_page_hears_its_cards_refused_before_the_stream_closes(kit):
    async def body(kit):
        await kit.open()
        await kit.say(_request("r1"))
        kit.seen()
        await kit.session.close("server_stopping")
        return kit.seen()

    found = _kinds(play(kit, body), "answered", "refusal", "closed")
    assert found == ["answered", "refusal", "closed"]


@pytest.mark.parametrize("next_one", ["prompt", "renew"])
def test_a_card_shows_no_words_of_an_earlier_turn(kit, next_one):
    async def body(kit):
        await kit.open()
        await kit.session.prompt("one")
        await kit.say(text("Earlier words."), _request("r1"))
        await kit.session.answer("r1", "deny")
        await kit.say(end())
        if next_one == "prompt":
            await kit.session.prompt("two")
        else:
            await kit.session.renew()
        await kit.say(_request("r2"))
        return [event for event in kit.seen() if event["kind"] == "approval"]

    first, second = play(kit, body)
    assert (first["last_lines"], second["last_lines"]) == (["Earlier words."], [])


def test_a_call_judged_when_the_conversation_closes_is_not_judged_again(made, monkeypatch):  # noqa: F811
    found, adapter = made
    held = _Held(monkeypatch)

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", SURVEY))
        await held.waiting()
        closing = asyncio.create_task(found.close())
        await loop_idle()
        found.scope_file.bind(SURVEY)
        held.release.set()
        await closing

    asyncio.run(body())
    assert len(held.scopes) == 1
    assert [answer[:2] for answer in adapter.answers] == [("r1", False)]


def test_a_refused_call_takes_its_earlier_one_shot_entry_away(kit):
    async def body(kit):
        await kit.open()
        await kit.say(_request("r1", SNAPSHOT, call="c1"))
        await kit.session.answer("r1", "once")
        held = len(kit.session.scope_file.scope.once)
        await kit.say(_request("r2", SNAPSHOT, call="c1"))
        await kit.session.answer("r2", "deny")
        return held, kit.session.scope_file.scope.once

    assert play(kit, body) == (1, ())


async def _strays(kit):
    await kit.begin()
    await kit.say(text(REPLY), end(), Unprompted(), text("Stray words."))


def test_the_line_about_words_not_shown_is_said_once(kit):
    async def body(kit):
        await _strays(kit)
        await kit.say(end(), Unprompted(), end())
        return said(kit.seen())

    assert play(kit, body).count(_rewrite.UNSHOWN) == 1


@pytest.mark.parametrize("next_one", ["prompt", "renew"])
def test_words_not_shown_are_forgotten_once_the_person_goes_on(kit, next_one):
    async def body(kit):
        await _strays(kit)
        await kit.say(FATAL)
        if next_one == "prompt":
            await kit.session.prompt("go on")
        else:
            await kit.session.renew()
        await kit.say(end())
        return said(kit.seen())

    assert _rewrite.UNSHOWN not in play(kit, body)


@pytest.mark.parametrize("ends", ["fatal", "renew"])
def test_a_turn_the_harness_began_is_over_once_the_agent_is_gone(kit, ends):
    async def body(kit):
        await kit.open()
        await kit.say(Unprompted())
        if ends == "fatal":
            await kit.say(FATAL)
        else:
            await kit.session.renew()
        await kit.session.rewrite(new(), None)

    play(kit, body)
    assert len(kit.sent) == 1


@pytest.mark.parametrize("first", ["prompt", "summary"])
def test_an_old_prompt_that_fails_late_leaves_the_new_summary_waited_for(renewable, first):
    async def body(kit):
        await kit.open()
        asked = kit.session.prompt("old") if first == "prompt" else _summarised(kit)
        old = await kit.waiting(asked)
        await kit.renew()
        fresh = await kit.waiting(_summarised(kit))
        await kit.fails(old, 0)
        with pytest.raises(SummaryRuns):
            await kit.session.choose(SURVEY)
        kit.gates[1].set()
        await fresh

    play(renewable, body)


def test_a_new_conversation_can_be_handed_a_draft_while_an_old_summary_still_waits(renewable):
    async def body(kit):
        await kit.open()
        old = await kit.waiting(_summarised(kit))
        await kit.renew()
        await kit.session.choose(SURVEY)
        await kit.fails(old, 0)
        return kit.session.binder.state()["draft"], kit.sent

    assert play(renewable, body) == (SURVEY, [])


def _summarised(kit):
    return kit.session.summarise(QUERY, "keyword", SHOWN, None)


def _new_file(request):
    return _request(request, WriteFile("content/drafts/new.md"), "Write")


def test_an_answer_that_ends_after_its_card_was_replaced_leaves_the_new_card(
    renewable, monkeypatch
):
    async def body(kit):
        await kit.open()
        await kit.say(_new_file("1"))
        gate = asyncio.Event()

        async def bind(_draft):
            await gate.wait()

        monkeypatch.setattr(kit.session.binder, "bind", bind)
        answering = asyncio.create_task(kit.session.answer("1", "draft"))
        await loop_idle()
        await kit.renew()
        await kit.say(_new_file("1"))
        gate.set()
        with pytest.raises(NoRequest):
            await answering
        return list(kit.session.pending), list(kit.adapter.answers)

    assert play(renewable, body) == (["1"], [])


class Slow(Scripted):
    def __init__(self):
        super().__init__()
        self.starting, self.ending = asyncio.Event(), asyncio.Event()
        self.runs = self.asked = False

    async def start(self, resume=None):
        await self.starting.wait()
        self.runs = True

    async def models(self):
        self.asked = True
        return []

    async def stop(self):
        await self.ending.wait()
        self.runs = False
        await super().stop()


@pytest.fixture
def slow_ones(tmp_path):
    scopes, agents = ScopeDirectory(tmp_path), []

    def spawn(_file):
        agents.append(Slow())
        return agents[-1]

    return Session(spawn, scopes.new_file(), _layout(tmp_path, scopes)), agents


async def _started(session, agents):
    agents[0].starting.set()
    await session.start()


def test_a_close_while_the_old_agent_ends_starts_no_new_one(slow_ones):
    session, agents = slow_ones

    async def body():
        await _started(session, agents)
        renewing = asyncio.create_task(session.renew())
        await loop_idle()
        closing = asyncio.create_task(session.close())
        await loop_idle()
        agents[0].ending.set()
        with pytest.raises(Busy):
            await renewing
        await asyncio.wait_for(closing, 5)
        with pytest.raises(Busy):
            await session.prompt("go")

    asyncio.run(body())
    assert [agent.runs for agent in agents] == [False]
    assert session.stopped and not session.scope_file.path.exists()


@pytest.mark.parametrize("again", [False, True])
def test_a_close_while_an_agent_starts_ends_it_too(slow_ones, again):
    session, agents = slow_ones

    async def body():
        if again:
            await _started(session, agents)
            agents[0].ending.set()
        starting = asyncio.create_task(session.renew() if again else session.start())
        await loop_idle()
        agents[-1].ending.set()
        closing = asyncio.create_task(session.close())
        await loop_idle()
        early = closing.done()
        agents[-1].starting.set()
        await asyncio.wait({starting})
        await asyncio.wait_for(closing, 5)
        await loop_idle()
        return early, starting.exception()

    assert asyncio.run(body()) == (False, None)
    assert agents[-1].asked is False
    assert [agent.runs for agent in agents] == [False] * len(agents)
    assert session.stopped
