import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from chitragupta.core import events


def _notice(text, channel="note"):
    return {"kind": "notice", "channel": channel, "text": text}


def test_a_notice_holds_its_kind_its_channel_and_the_line_printed_today():
    assert events.Notice.__required_keys__ == {"kind", "channel", "text"}
    assert events.Notice.__optional_keys__ == frozenset()


def test_an_event_with_no_sink_is_dropped(capsys):
    events.emit(_notice("nobody hears this"))
    assert capsys.readouterr() == ("", "")


def test_ignore_drops_what_it_is_given(capsys):
    assert events.ignore(_notice("x")) is None
    assert capsys.readouterr() == ("", "")


def test_a_sink_receives_every_event_emitted_inside_it_in_order():
    seen = []
    with events.sink(seen.append):
        events.emit(_notice("one"))
        events.emit({"kind": "parsed", "citekey": "k"})
    events.emit(_notice("after"))
    assert seen == [_notice("one"), {"kind": "parsed", "citekey": "k"}]


def test_a_nested_sink_hands_back_to_the_outer_one():
    outer, inner = [], []
    with events.sink(outer.append):
        with events.sink(inner.append):
            events.emit(_notice("in"))
        events.emit(_notice("out"))
    assert (outer, inner) == ([_notice("out")], [_notice("in")])


def test_current_is_the_sink_an_emit_would_reach():
    seen = []
    assert events.current() is events.ignore
    with events.sink(seen.append):
        assert events.current() == seen.append
    assert events.current() is events.ignore


def test_a_sink_is_removed_when_its_block_raises():
    seen = []
    with pytest.raises(KeyError):
        with events.sink(seen.append):
            raise KeyError("x")
    events.emit(_notice("after"))
    assert not seen


def test_two_threads_each_see_only_their_own_events():
    barrier = threading.Barrier(2)
    seen = {"a": [], "b": []}

    def work(name):
        with events.sink(seen[name].append):
            barrier.wait()
            events.emit(_notice(f"{name}1"))
            barrier.wait()
            events.emit(_notice(f"{name}2"))
            barrier.wait()

    threads = [threading.Thread(target=work, args=(name,)) for name in seen]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert seen == {
        "a": [_notice("a1"), _notice("a2")],
        "b": [_notice("b1"), _notice("b2")],
    }


def test_two_asyncio_tasks_each_see_only_their_own_events():
    seen = {"a": [], "b": []}

    async def work(name):
        with events.sink(seen[name].append):
            events.emit(_notice(f"{name}1"))
            await asyncio.sleep(0)
            events.emit(_notice(f"{name}2"))
            await asyncio.sleep(0)

    async def both():
        await asyncio.gather(work("a"), work("b"))

    asyncio.run(both())
    assert seen == {
        "a": [_notice("a1"), _notice("a2")],
        "b": [_notice("b1"), _notice("b2")],
    }


def test_a_pool_thread_does_not_inherit_the_callers_sink():
    seen = []
    with events.sink(seen.append), ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(events.emit, _notice("from the pool")).result()
        events.emit(_notice("from the caller"))
    assert seen == [_notice("from the caller")]
