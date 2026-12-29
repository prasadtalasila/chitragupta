import asyncio
import base64
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from chitragupta.webapp.agent import _local_http
from tests.webapp.agent.agent_app import loop_idle

PASSWORD = "s3cret-pass"
WAIT = 10


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        pass

    def _authorized(self):
        token = base64.b64encode(f"opencode:{PASSWORD}".encode()).decode()
        if self.headers.get("Authorization") == f"Basic {token}":
            return True
        self._send(401, b"")
        return False

    def _send(self, status, body, kind="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(length)) if length else None

    def do_GET(self):
        if not self._authorized():
            return
        if self.path == "/event":
            self._events()
        elif self.path == "/empty":
            self._send(204, b"")
        elif self.path == "/text":
            self._send(200, b"not json")
        else:
            self._send(200, json.dumps({"path": self.path}).encode())

    def do_POST(self):
        if not self._authorized():
            return
        seen = {"path": self.path, "body": self._body(), "type": self.headers["Content-Type"]}
        self.server.seen.append(seen)
        self._send(200, b"true")

    def do_DELETE(self):
        if self._authorized():
            self._send(404, b'{"error": "gone"}')

    def _chunk(self, data):
        self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
        self.wfile.flush()

    def _events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        self._chunk(b'data: {"type": "server.connected"}\n\n')
        self._chunk(b'data: {"type": "split",')
        self._chunk(b' "n": 1}\n\n: a comment\n\n')
        self._chunk(b'event: message\ndata: {"type": "two",\ndata: "lines": 2}\r\n\r\n')
        self._chunk(b"data: not json\n\n")
        if self.server.hold:
            self.server.release.wait(WAIT)
            self.close_connection = True
        else:
            self._chunk(b"")


@pytest.fixture
def server():
    found = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    found.seen, found.hold, found.release = [], False, threading.Event()
    thread = threading.Thread(target=found.serve_forever, daemon=True)
    thread.start()
    yield found
    found.release.set()
    found.shutdown()
    found.server_close()
    thread.join(WAIT)


def _client(server, password=PASSWORD):
    return _local_http.Client(server.server_address[1], password)


def test_a_get_answers_its_json(server):
    assert _client(server).request("GET", "/config") == {"path": "/config"}


def test_a_post_sends_json_and_reads_the_answer(server):
    assert _client(server).request("POST", "/permission/p1/reply", {"reply": "once"}) is True
    assert server.seen == [
        {"path": "/permission/p1/reply", "body": {"reply": "once"}, "type": "application/json"}
    ]


def test_an_empty_answer_is_none(server):
    assert _client(server).request("GET", "/empty") is None


def test_an_answer_that_is_not_json_raises(server):
    with pytest.raises(ValueError):
        _client(server).request("GET", "/text")


def test_a_wrong_password_raises_with_the_status(server):
    with pytest.raises(_local_http.HttpError) as caught:
        _client(server, "wrong").request("GET", "/config")
    assert caught.value.status == 401
    assert "GET /config" in str(caught.value)


def test_an_error_status_raises(server):
    with pytest.raises(_local_http.HttpError) as caught:
        _client(server).request("DELETE", "/api/permission/saved/x")
    assert caught.value.status == 404


def test_a_call_runs_in_a_thread(server):
    async def body():
        return await _client(server).call("POST", "/session/s/abort")

    assert asyncio.run(body()) is True


def _stream(server, client=None):
    async def body():
        loop = asyncio.get_running_loop()
        got, ended = asyncio.Queue(), loop.create_future()
        done = lambda: ended.set_result(1)  # noqa: E731
        events = _local_http.Events(client or _client(server), got.put_nowait, done)
        await asyncio.to_thread(events.open)
        items = [await asyncio.wait_for(got.get(), WAIT) for _ in range(4)]
        if server.hold:
            events.close()
            await loop_idle()
            return items, ended.done(), events
        await asyncio.wait_for(ended, WAIT)
        events.close()
        return items, True, events

    return asyncio.run(body())


def test_the_event_stream_hands_each_event_to_the_loop_in_order(server):
    items, ended, events = _stream(server)
    assert items == [
        {"type": "server.connected"},
        {"type": "split", "n": 1},
        {"type": "two", "lines": 2},
        None,
    ]
    assert ended
    assert not events.reading


def test_closing_the_stream_ends_its_thread_without_calling_ended(server):
    server.hold = True
    items, ended, events = _stream(server)
    assert len(items) == 4
    assert not ended
    assert not events.reading


def _held(server, monkeypatch):
    server.hold = True
    monkeypatch.setattr(socket.socket, "shutdown", lambda _self, _how: None)

    async def body():
        got = asyncio.Queue()
        events = _local_http.Events(_client(server), got.put_nowait, print)
        await asyncio.to_thread(events.open)
        for _ in range(4):
            await asyncio.wait_for(got.get(), WAIT)
        return events

    return asyncio.run(body())


def test_a_read_the_shutdown_leaves_blocked_is_ended_by_closing_its_handle(server, monkeypatch):
    real = socket.close
    closed = []

    def close(fd):
        closed.append(fd)
        real(fd)
        server.release.set()

    monkeypatch.setattr(socket, "close", close)
    events = _held(server, monkeypatch)
    events.close()
    assert len(closed) == 1
    assert not events.reading
    assert events._connection.sock is None


def test_a_read_that_outlasts_closing_its_handle_keeps_its_connection(server, monkeypatch):
    real = socket.close
    kept = []
    monkeypatch.setattr(socket, "close", kept.append)
    monkeypatch.setattr(_local_http, "OPEN_TIMEOUT", 0.2)
    events = _held(server, monkeypatch)
    events.close()
    assert len(kept) == 1
    assert events.reading
    assert events._connection.sock is not None
    server.release.set()
    events.join(WAIT)
    assert not events.reading
    real(kept[0])


def test_a_stream_the_server_refuses_raises(server):
    loop = asyncio.new_event_loop()
    events = _local_http.Events(_client(server, "wrong"), print, print, loop=loop)
    with pytest.raises(_local_http.HttpError):
        events.open()
    assert not events.reading
    loop.close()


def test_a_stream_whose_loop_has_closed_stops_reading(server):
    server.hold = True
    loop = asyncio.new_event_loop()
    events = _local_http.Events(_client(server), print, print, loop=loop)
    loop.close()
    events.open()
    events.join(WAIT)
    assert not events.reading
    events.close()


def test_closing_a_stream_never_opened_is_harmless(server):
    loop = asyncio.new_event_loop()
    _local_http.Events(_client(server), print, print, loop=loop).close()
    loop.close()


def test_a_server_that_is_gone_raises_and_leaves_nothing_open():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with pytest.raises(OSError):
        _local_http.Client(port, PASSWORD).request("GET", "/config", timeout=WAIT)


def test_waiting_on_a_stream_never_opened_returns_at_once(server):
    loop = asyncio.new_event_loop()
    events = _local_http.Events(_client(server), print, print, loop=loop)
    events.join(WAIT)
    assert not events.reading
    loop.close()


class Broken:
    def readline(self):
        raise OSError("reset")


def test_a_stream_that_breaks_calls_ended(server):
    async def body():
        ended = asyncio.get_running_loop().create_future()
        events = _local_http.Events(_client(server), print, lambda: ended.set_result(1))
        await asyncio.to_thread(events._read, Broken())
        return await asyncio.wait_for(ended, WAIT)

    assert asyncio.run(body()) == 1
