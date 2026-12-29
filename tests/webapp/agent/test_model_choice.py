import asyncio

import pytest

from chitragupta.webapp.agent import _model_choice
from chitragupta.webapp.agent._session_kit import Busy, ChoiceFixed, NotListed
from chitragupta.webapp.agent.adapter import Reported
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.session import Session
from tests.webapp.agent.agent_app import (
    TAB,
    eventually,
    make_agent,
    opened,
    loop_idle,
    served,
    turn_end,
)
from tests.webapp.agent.test_session import Scripted, _layout

A = {"id": "a", "name": "Model A", "resolved": "model-a", "efforts": ["low", "high"]}
B = {"id": "b", "name": "Model B", "resolved": None, "efforts": []}
A_HIGH = {"model": "a", "effort": "high"}
NONE = {"model": None, "effort": None}
END = {"kind": "turn_end", "seq": 0, "agent": None, "stop": "done", "session_id": "s"}


class Listing(Scripted):
    def __init__(self, options=(A, B)):
        super().__init__()
        self.options = list(options)
        self.gate = asyncio.Event()
        self.gate.set()
        self.did = []

    async def models(self):
        await self.gate.wait()
        return self.options

    async def choose(self, choice):
        self.did.append(("choose", choice))

    async def send(self, text):
        self.did.append(("send", text))


@pytest.fixture
def made(tmp_path):
    def build(*adapters):
        scopes = ScopeDirectory(tmp_path)
        queue = iter(adapters)
        return Session(lambda _file: next(queue), scopes.new_file(), _layout(tmp_path, scopes))

    return build


def _events(subscriber):
    found = []
    while not subscriber._queue.empty():
        found.append(subscriber._queue.get_nowait())
    return found


def _models(subscriber):
    return [event for event in _events(subscriber) if event["kind"] == "models"]


async def _turn_over(session, adapter):
    adapter.queue.put_nowait(dict(END))
    await eventually(lambda: not session.running)


def test_a_listed_pair_is_chosen_before_the_prompt_is_sent(made):
    async def body():
        adapter = Listing()
        session = made(adapter)
        await session.start()
        assert await session.prompt("one", A_HIGH) == 1
        await session.close()
        return adapter

    assert asyncio.run(body()).did == [("choose", A_HIGH), ("send", "one")]


def test_no_choice_leaves_the_agent_alone_even_when_its_list_never_comes(made):
    async def body():
        adapter = Listing()
        adapter.gate.clear()
        session = made(adapter)
        await session.start()
        await session.prompt("one")
        await session.close()
        return adapter

    assert asyncio.run(body()).did == [("send", "one")]


@pytest.mark.parametrize(
    "choice",
    [
        {"model": "z", "effort": None},
        {"model": "a", "effort": "bogus"},
        {"model": "b", "effort": "low"},
        {"model": None, "effort": "low"},
    ],
)
def test_a_choice_the_agent_does_not_list_is_refused_and_the_next_prompt_works(made, choice):
    async def body():
        adapter = Listing()
        session = made(adapter)
        await session.start()
        with pytest.raises(NotListed):
            await session.prompt("one", choice)
        assert (session.running, session.turn) == (False, 0)
        assert await session.prompt("two") == 1
        await session.close()
        return adapter

    assert asyncio.run(body()).did == [("send", "two")]


def test_a_choice_waits_for_a_late_list(made):
    async def body():
        adapter = Listing()
        adapter.gate.clear()
        session = made(adapter)
        await session.start()
        sending = asyncio.create_task(session.prompt("one", A_HIGH))
        await loop_idle()
        assert adapter.did == []
        adapter.gate.set()
        assert await sending == 1
        await session.close()

    asyncio.run(body())


def test_a_choice_is_refused_when_the_list_never_comes(made, monkeypatch):
    monkeypatch.setattr(_model_choice, "LIST_WAIT", 0.01)

    async def body():
        adapter = Listing()
        adapter.gate.clear()
        session = made(adapter)
        await session.start()
        with pytest.raises(NotListed):
            await session.prompt("one", A_HIGH)
        await session.close()

    asyncio.run(body())


def test_a_list_that_fails_is_no_list(made):
    class Failing(Listing):
        async def models(self):
            raise OSError("gone")

    async def body():
        session = made(Failing())
        await session.start()
        with pytest.raises(NotListed):
            await session.prompt("one", A_HIGH)
        await session.close()

    asyncio.run(body())


def test_the_first_prompt_fixes_the_choice(made):
    async def body():
        adapter = Listing()
        session = made(adapter)
        await session.start()
        await session.prompt("one", A_HIGH)
        await _turn_over(session, adapter)
        assert await session.prompt("two", A_HIGH) == 2
        await _turn_over(session, adapter)
        for other in (NONE, {"model": "a", "effort": "low"}):
            with pytest.raises(ChoiceFixed):
                await session.prompt("three", other)
            assert (session.running, session.turn) == (False, 2)
        await session.close()
        return adapter

    did = asyncio.run(body()).did
    assert did == [("choose", A_HIGH), ("send", "one"), ("send", "two")]


def test_a_session_closed_while_choosing_sends_nothing(made):
    async def body():
        adapter = Listing()
        session = made(adapter)

        async def choose(choice):
            await session.close()

        adapter.choose = choose
        await session.start()
        with pytest.raises(Busy):
            await session.prompt("one", A_HIGH)
        return adapter

    assert asyncio.run(body()).did == []


def test_the_page_hears_the_list_the_choice_and_the_reported_model(made):
    async def body():
        adapter = Listing()
        session = made(adapter)
        subscriber = session.attach()
        await session.start()
        await eventually(lambda: session.models.options)
        listed = _models(subscriber)
        await session.prompt("one", A_HIGH)
        fixed = _models(subscriber)
        for model in ("model-a", "model-a", "model-b"):
            adapter.queue.put_nowait(Reported(model))
        await eventually(lambda: session.models.running == "model-b")
        told = _models(subscriber)
        replayed = _events(session.attach())
        kept = [event["kind"] for event in session.buffer.after(0)]
        await session.close()
        return listed, fixed, told, replayed, kept

    listed, fixed, told, replayed, kept = asyncio.run(body())
    assert [(e["options"], e["choice"], e["fixed"], e["running"]) for e in listed] == [
        ([A, B], NONE, False, None)
    ]
    assert [(e["choice"], e["fixed"], e["running"]) for e in fixed] == [(A_HIGH, True, None)]
    assert [event["running"] for event in told] == ["model-a", "model-b"]
    assert [event["kind"] for event in replayed] == ["session", "prompt", "models"]
    assert kept == ["prompt"]


def test_a_model_reported_before_the_choice_is_forgotten(made):
    async def body():
        adapter = Listing()
        session = made(adapter)
        await session.start()
        adapter.queue.put_nowait(Reported("model-z"))
        await eventually(lambda: session.models.running)
        await session.prompt("one", A_HIGH)
        found = session.models.running
        await session.close()
        return found

    assert asyncio.run(body()) is None


def test_an_agent_that_lists_nothing_sends_no_models_event(made):
    async def body():
        adapter = Listing(options=())
        session = made(adapter)
        subscriber = session.attach()
        await session.start()
        await session.prompt("one")
        adapter.queue.put_nowait(Reported("model-a"))
        await eventually(lambda: session.models.running)
        found = _models(subscriber)
        await session.close()
        return found

    assert asyncio.run(body()) == []


def test_a_new_conversation_can_choose_again_and_a_resumed_one_shows_as_fixed(made):
    async def body():
        first, second = Listing(), Listing()
        session = made(first, second)
        subscriber = session.attach()
        await session.start("earlier")
        await eventually(lambda: session.models.options)
        resumed = _models(subscriber)
        await session.prompt("one", A_HIGH)
        await session.renew()
        renewed = _models(subscriber)
        await session.prompt("two", {"model": "b", "effort": None})
        await session.close()
        return resumed, renewed, second

    resumed, renewed, second = asyncio.run(body())
    assert [event["fixed"] for event in resumed] == [True]
    assert (renewed[-1]["fixed"], renewed[-1]["choice"], renewed[-1]["running"]) == (
        False,
        NONE,
        None,
    )
    assert second.did[0] == ("choose", {"model": "b", "effort": None})


def test_the_prompt_route_takes_a_choice_and_refuses_an_unlisted_one(
    tmp_path, app_dir, monkeypatch
):
    root = tmp_path / "project"
    (root / "content").mkdir(parents=True)
    monkeypatch.setenv("FAKE_CLAUDE_MODELS", "1")
    agent = make_agent(tmp_path, root, app_dir, monkeypatch)

    async def post(client, **choice):
        body = {"tab": TAB, "text": "hello", **choice}
        return await client.post("/api/agent/prompt", json=body)

    async def body():
        async with served(agent) as client, opened(client) as stream:
            listed = await stream.kind("models")
            unlisted = await post(client, model="z")
            long = await post(client, model="a" * 201)
            taken = await post(client, model="model-a", effort="high")
            await stream.until(turn_end)
            changed = await post(client, model="model-a", effort="low")
        return listed, unlisted, long, taken, changed

    listed, unlisted, long, taken, changed = asyncio.run(body())
    assert [option["id"] for option in listed["options"]] == ["model-a", "model-b"]
    assert (unlisted.status_code, unlisted.json()["detail"]) == (
        422,
        "the agent does not offer that model or effort",
    )
    assert (long.status_code, taken.status_code) == (422, 202)
    assert (changed.status_code, changed.json()["detail"]) == (
        422,
        "the first message fixed the model and effort; start a new conversation to change them",
    )


def test_a_page_that_attached_during_a_refused_prompt_hears_that_no_turn_runs(made):
    async def body():
        adapter = Listing()
        adapter.gate.clear()
        session = made(adapter)
        await session.start()
        sending = asyncio.create_task(session.prompt("one", {"model": "z", "effort": None}))
        await loop_idle()
        subscriber = session.attach()
        adapter.gate.set()
        with pytest.raises(NotListed):
            await sending
        states = [e["state"] for e in _events(subscriber) if e["kind"] == "session"]
        await session.close()
        return states

    assert asyncio.run(body()) == ["running", "idle"]


def test_a_new_conversation_during_the_wait_refuses_the_prompt_as_busy(made):
    async def body():
        first, second = Listing(), Listing()
        first.gate.clear()
        session = made(first, second)
        await session.start()
        sending = asyncio.create_task(session.prompt("one", A_HIGH))
        await loop_idle()
        await session.renew()
        with pytest.raises(Busy):
            await sending
        assert await session.prompt("two", A_HIGH) == 1
        await session.close()
        return first, second

    first, second = asyncio.run(body())
    assert (first.did, second.did) == ([], [("choose", A_HIGH), ("send", "two")])


def test_a_session_closed_during_the_checkpoint_sends_nothing(made, monkeypatch):
    async def body():
        adapter = Listing()
        session = made(adapter)
        bound = {"draft": "content/drafts/a.md", "new": False, "snapshot": None, "gate": "pass"}

        async def closing(*_args):
            await session.close()

        monkeypatch.setattr(session.binder, "state", lambda: bound)
        monkeypatch.setattr(session._runs, "start", closing)
        await session.start()
        with pytest.raises(Busy):
            await session.prompt("one")
        return adapter

    assert asyncio.run(body()).did == []


def test_an_agent_that_listed_nothing_is_asked_again_after_a_turn(made):
    async def body():
        adapter = Listing(options=())
        session = made(adapter)
        subscriber = session.attach()
        await session.start()
        await session.prompt("one")
        adapter.options = [A]
        await _turn_over(session, adapter)
        await eventually(lambda: session.models.options)
        found = _models(subscriber)
        await session.close()
        return found

    assert [event["fixed"] for event in asyncio.run(body())] == [True]


def test_a_conversation_that_could_not_be_resumed_can_still_choose(made):
    async def body():
        adapter = Listing()
        session = made(adapter)
        subscriber = session.attach()
        await session.start("gone")
        adapter.session_id = "fresh"
        adapter.queue.put_nowait({"kind": "session", "seq": 0, "agent": None})
        await eventually(lambda: not session.resumed)
        session.attach()
        await session.close()
        return [e for e in _events(subscriber) if e and e["kind"] == "session"][-1]["resumed"]

    assert asyncio.run(body()) is False


def test_before_any_agent_started_every_choice_is_refused_and_ending_is_safe():
    async def body():
        found = _model_choice.ModelChoice(lambda: None)
        found.end()
        with pytest.raises(NotListed):
            await found.settle(Listing(), A_HIGH, started=False)

    asyncio.run(body())
