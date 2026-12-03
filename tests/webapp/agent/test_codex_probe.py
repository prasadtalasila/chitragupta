import asyncio
import json
from pathlib import Path

import pytest

from chitragupta.webapp.agent import _codex_checks as checks
from chitragupta.webapp.agent import _codex_probe as probe

CODEX = Path(__file__).resolve().parents[2] / "fixtures" / "harness_payloads" / "codex_app_server"


def _records(name):
    lines = (CODEX / name).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def _probe_thread(records):
    started = next(
        r["msg"] for r in records if r["dir"] == "sent" and r["msg"].get("method") == "thread/start"
    )
    rpc = started["id"]
    answer = next(r["msg"] for r in records if r["dir"] == "recv" and r["msg"].get("id") == rpc)
    return started["params"], answer["result"]["thread"]["id"]


def _replayed(name):
    records = _records(name)
    params, thread = _probe_thread(records)
    found = probe.Probe(thread)
    replies = []
    for record in records:
        if record["dir"] == "recv" and "method" in record["msg"] and found.owns(record["msg"]):
            replies += found.read(record["msg"])
    return params, found, replies


def test_the_real_codex_asked_before_ls_and_the_adapter_started():
    params, found, replies = _replayed("probe_asked.jsonl")
    assert params["modelProvider"] == params["model"] == probe.PROVIDER
    assert params["ephemeral"] is True and params["approvalPolicy"] == "untrusted"
    assert (found.asked, found.ran, found.ended.is_set()) == (True, False, True)
    assert found.verdict() is None
    assert [r["result"] for r in replies] == [{"decision": "decline"}]


def test_the_real_codex_ran_ls_unasked_when_its_policy_allowed_it():
    _, found, replies = _replayed("probe_unasked.jsonl")
    assert (found.asked, found.ran) == (False, True)
    assert found.verdict() == probe.RAN
    assert replies == []


def test_the_threads_parameters_name_the_stand_in_and_the_webapps_policy(tmp_path):
    params = probe.params(tmp_path, 4321)
    provider = params["config"][f"model_providers.{probe.PROVIDER}"]
    assert provider["base_url"] == "http://127.0.0.1:4321/v1"
    assert provider["wire_api"] == "responses"
    assert {k: params[k] for k in checks.THREAD} == checks.THREAD
    assert params["cwd"] == str(tmp_path) and params["ephemeral"] is True
    assert probe.turn("t")["threadId"] == "t"


def _message(method, rpc=None, **params):
    found = {"method": method, "params": {"threadId": "t", **params}}
    return found | ({"id": rpc} if rpc is not None else {})


def _ended(found):
    found.read(_message("turn/completed"))
    return found


def test_a_request_is_declined_and_only_a_command_request_counts_as_asked():
    found = probe.Probe("t")
    (reply,) = found.read(_message("item/tool/requestUserInput", 3))
    assert reply == {"jsonrpc": "2.0", "id": 3, "result": {"decision": "decline"}}
    assert not found.asked
    found.read(_message("item/commandExecution/requestApproval", 4))
    assert found.asked
    declined = {"type": "commandExecution", "status": "declined"}
    found.read(_message("item/completed", item=declined))
    assert _ended(found).verdict() is None


@pytest.mark.parametrize(
    "message",
    [
        _message("item/commandExecution/outputDelta", delta="a.md"),
        _message("item/completed", item={"type": "commandExecution", "status": "completed"}),
        _message("item/completed", item={"type": "commandExecution", "status": "failed"}),
    ],
)
def test_a_command_that_ran_is_refused_even_after_asking(message):
    found = probe.Probe("t")
    found.read(_message("item/commandExecution/requestApproval", 1))
    found.read(message)
    assert _ended(found).verdict() == probe.RAN


def test_a_turn_with_no_request_or_one_unfinished_is_refused():
    quiet = _ended(probe.Probe("t"))
    quiet.read(_message("item/completed", item={"type": "agentMessage", "status": "completed"}))
    assert quiet.verdict() == probe.UNASKED.format(why="ended without a request")
    waiting = probe.Probe("t")
    waiting.read(_message("item/commandExecution/requestApproval", 1))
    assert waiting.verdict() == probe.UNASKED.format(why="did not finish in time")


def test_only_the_probes_own_thread_is_its():
    found = probe.Probe("t")
    assert found.owns(_message("turn/completed"))
    assert not found.owns({"method": "turn/completed", "params": {"threadId": "u"}})
    assert not found.owns({"method": "thread/started"})


async def _exchange(port, request):
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(request)
    await writer.drain()
    if not request.endswith(b"\r\n\r\n") and b"\r\n\r\n" not in request:
        writer.close()
        return b""
    found = await reader.read()
    writer.close()
    return found


def _post(body=b'{"input": []}'):
    head = f"POST /v1/responses HTTP/1.1\r\nHost: x\r\nContent-Length: {len(body)}\r\n\r\n"
    return head.encode() + body


def _items(answer):
    lines = answer.decode().split("\r\n\r\n", 1)[1].splitlines()
    events = [json.loads(line[6:]) for line in lines if line.startswith("data: ")]
    return [e["item"] for e in events if e["type"] == "response.output_item.done"]


def test_the_stand_in_calls_ls_once_then_answers():
    async def body():
        async with probe.standin() as port:
            broken = await _exchange(port, b"POST /v1/responses HTTP/1.1\r\nContent-Le")
            first = await _exchange(port, _post())
            listed = await _exchange(port, b"GET /v1/models HTTP/1.1\r\nHost: x\r\n\r\n")
            second = await _exchange(port, _post(b""))
            odd = await _exchange(port, b"POST /v1/responses HTTP/1.1\r\nContent-Length: x\r\n\r\n")
        return broken, first, listed, second, odd

    broken, first, listed, second, odd = asyncio.run(asyncio.wait_for(body(), 20))
    assert broken == odd == b""
    (call,) = _items(first)
    assert (call["type"], call["name"]) == ("function_call", "exec_command")
    assert json.loads(call["arguments"]) == {"cmd": probe.LINE}
    assert b"text/event-stream" in first.split(b"\r\n\r\n")[0]
    assert listed.endswith(b'{"data": [], "models": []}')
    (message,) = _items(second)
    assert message["type"] == "message" and message["content"][0]["text"] == "done"
