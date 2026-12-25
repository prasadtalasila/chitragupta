import asyncio

import pytest

from chitragupta.webapp.agent.adapter import Background
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.session import Session
from chitragupta.webapp.agent._event_buffer import EventBuffer
from tests.webapp.agent.agent_app import eventually
from tests.webapp.agent.test_session import Scripted, _drained, _layout, _request

KEPT_OUT = {"session", "models", "closed"}


def _text(delta, agent=None):
    return {"kind": "text", "seq": 0, "agent": agent, "delta": delta}


def _command(call):
    return {
        "kind": "command",
        "seq": 0,
        "agent": None,
        "call": call,
        "tool": "Bash",
        "subject": "ls",
    }


def _result(call):
    return {
        "kind": "result",
        "seq": 0,
        "agent": None,
        "call": call,
        "ok": True,
        "output": "x",
        "truncated": False,
    }


def _error(message):
    return {"kind": "error", "seq": 0, "agent": None, "message": message, "fatal": False}


def _turn_end():
    return {"kind": "turn_end", "seq": 0, "agent": None, "stop": "done", "session_id": None}


FIRST_TURN = [
    *[_text(f"a{n} ") for n in range(5)],
    _command("c1"),
    *[_text(f"b{n} ") for n in range(3)],
    *[_text(f"s{n} ", "sub") for n in range(2)],
    *[_text(f"c{n} ") for n in range(2)],
    Background(("task-1",)),
    *[_text(f"d{n} ") for n in range(3)],
    _request("r1"),
    _text("e0 "),
    _result("c1"),
    _error("slow"),
    *[_text(f"f{n} ") for n in range(4)],
    Background(()),
    _turn_end(),
]

SECOND_TURN = [*[_text(f"g{n} ") for n in range(6)], _command("c2"), _text("h0 "), _text("h1 ")]


class Gated(Scripted):
    held = False

    async def messages(self):
        while True:
            self.idle = True
            item = await self.queue.get()
            self.idle = False
            if item is None:
                return
            if isinstance(item, asyncio.Event):
                self.held = True
                await item.wait()
                self.held = False
                continue
            yield item


@pytest.fixture
def made(tmp_path):
    scopes = ScopeDirectory(tmp_path)
    adapter = Gated()
    found = Session(lambda _file: adapter, scopes.new_file(), _layout(tmp_path, scopes))
    return found, adapter


def _queued(subscriber):
    found = []
    while not subscriber._queue.empty():
        event = subscriber._queue.get_nowait()
        if event is not None:
            found.append(event)
    return found


async def _fed(found, adapter, items):
    for item in items:
        adapter.queue.put_nowait(item)
    await _drained(adapter)


async def _two_turns(found, adapter):
    await found.start()
    live = found.attach()
    await found.prompt("one")
    await _fed(found, adapter, FIRST_TURN)
    await found.answer("r1", "once")
    await found.prompt("two")
    await _fed(found, adapter, SECOND_TURN)
    return _queued(live)


def _joined(events):
    out = []
    for event in events:
        last = out[-1] if out else None
        if (
            event["kind"] == "text"
            and last
            and last["kind"] == "text"
            and last["agent"] == event["agent"]
        ):
            out[-1] = {**last, "seq": event["seq"], "delta": last["delta"] + event["delta"]}
        else:
            out.append(event)
    return out


def _replay(found, after):
    events = _queued(found.attach(after))
    assert events[0]["kind"] == "session"
    return [event for event in events[1:] if event["kind"] not in KEPT_OUT]


def _expected(live, after):
    since = next(e["seq"] for e in reversed(live) if e["kind"] == "prompt")
    return _joined(
        [e for e in live if e["kind"] not in KEPT_OUT and e["seq"] > after and e["seq"] >= since]
    )


def _shown(events, after):
    applied = [event for event in events if event["seq"] > after]
    texts = {}
    for event in applied:
        if event["kind"] == "text":
            texts[event["agent"]] = texts.get(event["agent"], "") + event["delta"]
    others = [(event["kind"], event["seq"]) for event in applied if event["kind"] != "text"]
    return texts, others


def test_a_replay_after_every_seq_of_a_turn_is_the_live_stream_joined(made):
    found, adapter = made
    live = asyncio.run(_two_turns(found, adapter))
    seqs = [event["seq"] for event in live]
    cuts = [0, *seqs, max(seqs) + 100]
    for after in cuts:
        replay = _replay(found, after)
        assert replay == _expected(live, after), after
        assert [e["seq"] for e in replay] == sorted({e["seq"] for e in replay})


def test_every_kind_of_cut_is_covered(made):
    found, adapter = made
    live = asyncio.run(_two_turns(found, adapter))
    second = next(e["seq"] for e in reversed(live) if e["kind"] == "prompt")
    text = [e for e in live if e["kind"] == "text" and e["seq"] > second]
    inside, last = text[2]["seq"], text[5]["seq"]
    command = next(e["seq"] for e in live if e["kind"] == "command" and e["seq"] > second)
    before_reset = next(e["seq"] for e in live if e["kind"] == "text")
    stale = max(e["seq"] for e in live) + 100
    for after in (inside, last, command, 0, stale, before_reset):
        replay = _replay(found, after)
        current = [e for e in live if e["seq"] >= second and e["kind"] not in KEPT_OUT]
        assert _shown(current, after) == _shown(
            [*[e for e in current if e["seq"] <= after], *replay], after
        )
    assert [e["delta"] for e in _replay(found, inside) if e["kind"] == "text"] == [
        "g3 g4 g5 ",
        "h0 h1 ",
    ]
    assert _replay(found, last)[0]["kind"] == "command"
    assert _replay(found, stale) == []
    assert _replay(found, before_reset) == _replay(found, 0)


def test_a_full_replay_holds_one_text_event_per_run_and_never_joins_other_kinds(made):
    found, adapter = made
    live = asyncio.run(_two_turns(found, adapter))
    replay = _replay(found, 0)
    assert [e["kind"] for e in replay] == ["prompt", "text", "command", "text"]
    assert [e["delta"] for e in replay if e["kind"] == "text"] == ["g0 g1 g2 g3 g4 g5 ", "h0 h1 "]
    deltas = [e for e in live if e["kind"] == "text"]
    assert replay[1]["seq"] == deltas[-3]["seq"]
    assert replay[3]["seq"] == deltas[-1]["seq"]


def test_the_first_turn_keeps_its_cards_tools_and_agents_apart(made):
    found, adapter = made

    async def body():
        await found.start()
        live = found.attach()
        await found.prompt("one")
        await _fed(found, adapter, FIRST_TURN)
        return _queued(live)

    live = asyncio.run(body())
    replay = _replay(found, 0)
    assert replay == _expected(live, 0)
    kinds = [e["kind"] if e["kind"] != "text" else e["agent"] or "text" for e in replay]
    assert kinds == [
        "prompt",
        "text",
        "command",
        "text",
        "sub",
        "text",
        "approval",
        "text",
        "result",
        "error",
        "text",
        "turn_end",
    ]


def test_a_pending_card_is_replayed_only_to_a_page_that_has_not_seen_it(made):
    found, adapter = made

    async def body():
        await found.start()
        await found.prompt("one")
        await _fed(found, adapter, [_text("a "), _request("r1"), _turn_end()])
        card = found.pending["r1"].event
        await found.prompt("two")
        return card

    card = asyncio.run(body())
    assert [e["kind"] for e in _replay(found, 0)] == ["prompt", "approval"]
    assert [e["kind"] for e in _replay(found, card["seq"] - 1)] == ["prompt", "approval"]
    assert [e["kind"] for e in _replay(found, card["seq"])] == ["prompt"]


def test_a_reattach_while_deltas_arrive_leaves_no_gap_and_no_duplicate(made):
    found, adapter = made
    deltas = [_text(f"w{n} ") for n in range(40)]

    async def body():
        await found.start()
        first = found.attach()
        await found.prompt("go")
        await _fed(found, adapter, deltas[:15])
        seen = [first._queue.get_nowait() for _ in range(9)]
        cut = max(event["seq"] for event in seen if event["kind"] != "session")
        gate = asyncio.Event()
        for item in (deltas[15], gate, *deltas[16:]):
            adapter.queue.put_nowait(item)
        await eventually(lambda: adapter.held)
        second = found.attach(cut)
        gate.set()
        await _drained(adapter)
        return seen, cut, _queued(second)

    seen, cut, after = asyncio.run(body())
    page = [e for e in seen if e["kind"] != "session"] + [
        e for e in after if e["kind"] != "session"
    ]
    applied, last = [], 0
    for event in page:
        if event["seq"] > last:
            applied.append(event)
            last = event["seq"]
    assert "".join(e["delta"] for e in applied if e["kind"] == "text") == "".join(
        d["delta"] for d in deltas
    )
    assert [e["seq"] for e in after[1:]] == sorted(e["seq"] for e in after[1:])
    assert after[1]["seq"] > cut


def test_the_buffer_folds_long_runs_and_cuts_one_at_any_seq():
    buffer = EventBuffer()
    for n in range(5000):
        buffer.add({**_text(f"{n},"), "seq": n + 1})
    buffer.add({**_command("c"), "seq": 6000})
    held = buffer.after(0)
    assert len(held) == 2
    assert held[0]["delta"] == "".join(f"{n}," for n in range(5000))
    assert held[0]["seq"] == 5000
    assert held[-1]["kind"] == "command"
    assert buffer.after(4998)[0] == {**_text("4998,4999,"), "seq": 5000}
    assert buffer.after(5000) == [held[1]]
    assert buffer.after(5999)[0] is held[1]


def test_dropping_a_summary_keeps_every_other_event():
    buffer = EventBuffer()
    buffer.add({**_text("a"), "seq": 1})
    buffer.add({"kind": "summary", "seq": 2, "agent": None, "id": "s1"})
    buffer.add({"kind": "summary", "seq": 3, "agent": None, "id": "s2"})
    buffer.add({**_text("b"), "seq": 4})
    buffer.drop("summary", "s1")
    assert [(e["kind"], e["seq"]) for e in buffer.after(0)] == [
        ("text", 1),
        ("summary", 3),
        ("text", 4),
    ]
