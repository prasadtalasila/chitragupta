import asyncio

import pytest

from chitragupta.webapp.agent import _codex_checks as checks
from chitragupta.webapp.agent._codex_rpc import Calls


def _answering(calls, reply):
    sent = []

    async def write(message):
        sent.append(message)
        if reply is not None:
            calls.settle({"id": message["id"], **reply})
        return True

    return write, sent


def test_a_call_returns_the_result_its_answer_carries():
    calls = Calls()
    write, sent = _answering(calls, {"result": {"ok": 1}})
    assert asyncio.run(calls.call(write, "config/read", {"a": 1}, 1.0)) == {"ok": 1}
    assert sent == [{"jsonrpc": "2.0", "id": 1, "method": "config/read", "params": {"a": 1}}]


def test_a_result_that_is_not_an_object_is_empty():
    calls = Calls()
    write, _ = _answering(calls, {"result": [1]})
    assert asyncio.run(calls.call(write, "m", {}, 1.0)) == {}


def test_an_error_answer_is_a_refusal_naming_the_method():
    calls = Calls()
    write, _ = _answering(calls, {"error": {"message": "no"}})
    with pytest.raises(checks.Refused, match="Codex refused m: no"):
        asyncio.run(calls.call(write, "m", {}, 1.0))


def test_an_error_with_no_message_says_so():
    calls = Calls()
    write, _ = _answering(calls, {"error": None})
    with pytest.raises(checks.Refused, match="no reason given"):
        asyncio.run(calls.call(write, "m", {}, 1.0))


def test_an_unsent_call_is_refused():
    async def write(_message):
        return False

    with pytest.raises(checks.Refused, match="did not take the m request"):
        asyncio.run(Calls().call(write, "m", {}, 1.0))


def test_an_unanswered_call_times_out():
    calls = Calls()
    write, _ = _answering(calls, None)
    with pytest.raises(checks.Refused, match="did not answer m in time"):
        asyncio.run(calls.call(write, "m", {}, 0.01))


def test_ids_count_up_from_one():
    calls = Calls()
    assert [calls.next_id(), calls.next_id()] == [1, 2]


def test_settling_an_unknown_or_settled_id_changes_nothing():
    async def run():
        calls = Calls()
        calls.settle({"id": 9})
        waiting = asyncio.get_running_loop().create_future()
        waiting.set_result("first")
        calls._waiting[1] = waiting
        calls.settle({"id": 1})
        return waiting.result()

    assert asyncio.run(run()) == "first"


def test_an_exit_fails_every_waiting_call_once():
    async def run():
        calls = Calls()
        loop = asyncio.get_running_loop()
        open_, done = loop.create_future(), loop.create_future()
        done.set_result("kept")
        calls._waiting.update({1: open_, 2: done})
        calls.fail_all(3)
        return open_, done

    open_, done = asyncio.run(run())
    with pytest.raises(checks.Refused, match=r"exit code 3"):
        open_.result()
    assert done.result() == "kept"
