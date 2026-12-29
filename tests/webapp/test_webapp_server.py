import asyncio
import contextlib
import http.client
import json
import os
import select
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import weakref
from pathlib import Path

import httpx
import pytest

from chitragupta.core import webapp_runtime
from chitragupta.webapp import _server
from chitragupta.webapp._app import build_app
from tests.conftest import REPO_ROOT
from tests.webapp.agent.streaming import Events
from tests.webapp.conftest import idle_sessions, make_app_dir

TOKEN = "t" * 43


def test_bind_is_loopback_on_port_zero():
    sock = _server.bind_socket(0)
    try:
        host, port = sock.getsockname()
        assert host == "127.0.0.1"
        assert port > 0
    finally:
        sock.close()


def test_taken_port_raises():
    holder = socket.socket()
    holder.bind(("127.0.0.1", 0))
    holder.listen()
    try:
        with pytest.raises(_server.PortUnavailable):
            _server.bind_socket(holder.getsockname()[1])
    finally:
        holder.close()


def test_non_loopback_bind_is_fatal(monkeypatch):
    monkeypatch.setattr(_server, "LOOPBACK", "0.0.0.0")
    with pytest.raises(RuntimeError, match="loopback"):
        _server.bind_socket(0)


def _get(port, host, token=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Host": host}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    conn.request("GET", "/api/status", headers=headers)
    status = conn.getresponse().status
    conn.close()
    return status


def test_real_uvicorn_round_trip(app_dir, sessions):
    sock = _server.bind_socket(0)
    port = sock.getsockname()[1]
    server = _server.make_server(
        build_app(port=port, token=TOKEN, static_dir=app_dir, sessions=sessions)
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.02)
        assert server.started
        assert _get(port, f"127.0.0.1:{port}", TOKEN) == 200
        assert _get(port, f"evil.example:{port}", TOKEN) == 403
        assert _get(port, f"127.0.0.1:{port}") == 401
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()


def test_serve_runs_the_server_on_the_given_socket(monkeypatch):
    seen = {}

    class FakeServer:
        def run(self, sockets):
            seen["sockets"] = sockets

    monkeypatch.setattr(_server, "make_server", lambda app, on_stopping=(): FakeServer())
    _server.serve("app", "sock")
    assert seen == {"sockets": ["sock"]}


@pytest.mark.parametrize("platform, reuse", [("linux", True), ("win32", False)])
def test_address_reuse_only_where_it_cannot_steal_a_port(monkeypatch, platform, reuse):
    monkeypatch.setattr(_server.sys, "platform", platform)
    sock = _server.bind_socket(0)
    try:
        assert bool(sock.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR)) is reuse
    finally:
        sock.close()


DEADLINE = 60


def _shell_claude(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "claude").write_text("#!/bin/sh\n", encoding="utf-8")
    (bin_dir / "claude").chmod(0o755)
    return bin_dir


def _start_webapp(tmp_path, app_dir, bin_dir, prelude="", **env_extra):
    shutil.copy(REPO_ROOT / "config.toml.example", tmp_path / "config.toml")
    env = {
        **os.environ,
        **env_extra,
        "PYTHONPATH": str(REPO_ROOT),
        "CHITRAGUPTA_PROJECT": str(tmp_path),
        "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
    }
    code = (
        f"{prelude}import sys\nfrom pathlib import Path\n"
        "from chitragupta.core import webapp_build\n"
        f"webapp_build.APP_DIR = Path({str(app_dir)!r})\n"
        "from chitragupta.__main__ import main\n"
        "sys.exit(main(['webapp', '--no-browser', '--agent', 'claude']))\n"
    )
    return subprocess.Popen(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )


def _first_line(child):
    ready, _, _ = select.select([child.stdout], [], [], DEADLINE)
    assert ready, "the webapp printed nothing"
    return child.stdout.readline()


def _stop_group(child):
    with contextlib.suppress(ProcessLookupError):
        os.killpg(child.pid, signal.SIGKILL)
    child.communicate(timeout=DEADLINE)


@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM cannot be sent to a child on Windows")
def test_sigterm_stops_cleanly_and_removes_the_runtime_files(tmp_path, app_dir):
    child = _start_webapp(tmp_path, app_dir, _shell_claude(tmp_path))
    try:
        assert "#token=" in _first_line(child)
        runtime = webapp_runtime.folder(tmp_path)
        assert (runtime / "server.json").exists()
        child.send_signal(signal.SIGTERM)
        assert child.wait(timeout=20) == 0
    finally:
        _stop_group(child)
    assert not (runtime / "server.json").exists()
    assert not (runtime / "open.html").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="SIGINT cannot be sent to a child on Windows")
def test_a_sigint_before_uvicorn_listens_stops_a_server_started_with_sigint_ignored(
    tmp_path, app_dir
):
    prelude = "import signal\nsignal.signal(signal.SIGINT, signal.SIG_IGN)\n"
    child = _start_webapp(tmp_path, app_dir, _shell_claude(tmp_path), prelude)
    try:
        assert "#token=" in _first_line(child)
        child.send_signal(signal.SIGINT)
        assert child.wait(timeout=20) == 0
    finally:
        _stop_group(child)
    assert not (webapp_runtime.folder(tmp_path) / "server.json").exists()


@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM], ids=["SIGINT", "SIGTERM"])
def test_a_stop_signal_before_the_server_exists_stops_it_once_it_does(monkeypatch, sig):
    before = signal.getsignal(sig)
    seen = {}

    class FakeServer:
        should_exit = False

        def run(self, sockets):
            seen["should_exit"] = self.should_exit

    monkeypatch.setattr(_server, "make_server", lambda app, on_stopping=(): FakeServer())
    previous = _server.catch_stop_signals()
    try:
        signal.raise_signal(sig)
        _server.serve("app", "sock")
    finally:
        _server.restore_signals(previous)
    assert seen == {"should_exit": True}
    assert signal.getsignal(sig) is before


def test_a_stop_signal_while_the_server_runs_reaches_it(monkeypatch):
    seen = {}

    class FakeServer:
        should_exit = False

        def run(self, sockets):
            signal.raise_signal(signal.SIGINT)
            seen["should_exit"] = self.should_exit

    monkeypatch.setattr(_server, "make_server", lambda app, on_stopping=(): FakeServer())
    previous = _server.catch_stop_signals()
    try:
        _server.serve("app", "sock")
    finally:
        _server.restore_signals(previous)
    assert seen == {"should_exit": True}


def test_a_stop_signal_handled_inside_a_finalizer_is_not_lost(monkeypatch):
    seen = {}

    class FakeServer:
        should_exit = False

        def run(self, sockets):
            seen["should_exit"] = self.should_exit

    class Doomed:
        pass

    monkeypatch.setattr(_server, "make_server", lambda app, on_stopping=(): FakeServer())
    previous = _server.catch_stop_signals()
    try:
        doomed = Doomed()
        weakref.finalize(doomed, signal.raise_signal, signal.SIGINT)
        del doomed
        _server.serve("app", "sock")
    finally:
        _server.restore_signals(previous)
    assert seen == {"should_exit": True}


def test_the_server_pins_its_parser_and_trusts_no_proxy(app_dir, sessions):
    app = build_app(port=1, token=TOKEN, static_dir=app_dir, sessions=sessions)
    config = _server.make_server(app).config
    assert config.http == "h11"
    assert config.ws == "none"
    assert config.proxy_headers is False
    assert config.server_header is False
    assert config.access_log is False


def test_on_started_runs_while_the_server_is_serving(monkeypatch):
    seen = []

    class FakeServer:
        started = False
        should_exit = False

        def run(self, sockets):
            self.started = True
            deadline = time.monotonic() + 5
            while not seen and time.monotonic() < deadline:
                time.sleep(0.01)
            seen.append("run returned")

    monkeypatch.setattr(_server, "make_server", lambda app, on_stopping=(): FakeServer())
    _server.serve("app", "sock", on_started=lambda: seen.append("opened"))
    assert seen == ["opened", "run returned"]


def test_on_started_is_skipped_when_the_server_never_starts(monkeypatch):
    seen = []

    class FakeServer:
        started = False
        should_exit = True

        def run(self, sockets):
            pass

    monkeypatch.setattr(_server, "make_server", lambda app, on_stopping=(): FakeServer())
    before = set(threading.enumerate())
    _server.serve("app", "sock", on_started=lambda: seen.append("opened"))
    for watcher in set(threading.enumerate()) - before:
        watcher.join(5)
        assert not watcher.is_alive()
    assert seen == []


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    sock = _server.bind_socket(0)
    port = sock.getsockname()[1]
    app_dir = make_app_dir(tmp_path_factory.mktemp("app"))
    sessions = idle_sessions(tmp_path_factory.mktemp("scopes"))
    server = _server.make_server(
        build_app(port=port, token=TOKEN, static_dir=app_dir, sessions=sessions)
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    yield port
    server.should_exit = True
    thread.join(timeout=10)
    sock.close()


def _raw(port, head, body=b""):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
        conn.sendall(head.replace("\n", "\r\n").encode("latin-1") + b"\r\n" + body)
        reply = b""
        while b"\r\n" not in reply:
            chunk = conn.recv(4096)
            if not chunk:
                break
            reply += chunk
    return int(reply.split(b" ", 2)[1]) if reply else None


def _head(path, port, extra=""):
    return f"GET {path} HTTP/1.1\nHost: 127.0.0.1:{port}\nConnection: close\n{extra}"


@pytest.mark.parametrize(
    "path",
    [
        "/api/status",
        "/api",
        "//api/status",
        "/API/status",
        "/x/../api/status",
        "/%2e%2e/api/status",
        "/%61pi/status",
        "/api%2fstatus",
        "/api/status/",
        "/./api/status",
    ],
)
def test_no_path_spelling_reaches_the_api_without_the_token(live, path):
    assert _raw(live, _head(path, live)) in {401, 404}


def test_the_token_still_works_on_the_wire(live):
    assert _raw(live, _head("/api/status", live, f"Authorization: Bearer {TOKEN}\n")) == 200


@pytest.mark.parametrize("path", ["/../config.toml", "/%2e%2e/config.toml", "/..%2fconfig.toml"])
def test_static_traversal_on_the_wire(live, path):
    assert _raw(live, _head(path, live)) == 404


@pytest.mark.parametrize(
    "extra", ["Host: 127.0.0.1:{port}\n", "Authorization: Bearer x\nAuthorization: Bearer x\n"]
)
def test_a_repeated_security_header_on_the_wire(live, extra):
    assert _raw(live, _head("/api/status", live, extra.format(port=live))) == 400


def test_an_absolute_form_target_is_not_served(live):
    head = (
        f"GET http://evil.example/api/status HTTP/1.1\nHost: 127.0.0.1:{live}\nConnection: close\n"
    )
    assert _raw(live, head) != 200


def test_a_websocket_upgrade_never_reaches_the_app(live):
    extra = (
        "Upgrade: websocket\nConnection: Upgrade\nSec-WebSocket-Version: 13\n"
        "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\n"
        f"Authorization: Bearer {TOKEN}\n"
    )
    head = f"GET /api/status HTTP/1.1\nHost: 127.0.0.1:{live}\n{extra}"
    assert _raw(live, head) != 101


def test_chunked_cannot_carry_a_body_past_the_limit(live):
    head = (
        f"POST /api/status HTTP/1.1\nHost: 127.0.0.1:{live}\nOrigin: http://127.0.0.1:{live}\n"
        f"Authorization: Bearer {TOKEN}\nContent-Length: 5\nTransfer-Encoding: chunked\n"
        "Connection: close\n"
    )
    assert _raw(live, head, b"5\r\nhello\r\n0\r\n\r\n") == 400


def test_stopping_callbacks_run_together_and_a_failure_or_overrun_stops_none(caplog):
    seen = []

    async def failing():
        seen.append("failing")
        raise RuntimeError("boom")

    async def slow():
        seen.append("slow")
        await asyncio.sleep(10)

    async def quick():
        seen.append("quick")

    async def body():
        started = time.monotonic()
        await _server.run_stopping([failing, slow, quick], bound=0.2)
        return time.monotonic() - started

    assert asyncio.run(body()) < 5
    assert sorted(seen) == ["failing", "quick", "slow"]
    assert "on_stopping callback failed" in caplog.text
    assert "did not finish within 0.2 s" in caplog.text


def test_a_callback_that_refuses_to_be_cancelled_does_not_stretch_the_bound():
    async def stubborn():
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            await asyncio.sleep(10)

    async def body():
        started = time.monotonic()
        await _server.run_stopping([stubborn], bound=0.2)
        return time.monotonic() - started

    assert asyncio.run(body()) < 5


async def _endless(scope, receive, send):
    if scope["type"] == "lifespan":
        while (await receive())["type"] != "lifespan.shutdown":
            await send({"type": "lifespan.startup.complete"})
        await send({"type": "lifespan.shutdown.complete"})
        return
    await send({"type": "http.response.start", "status": 200, "headers": []})
    while True:
        await send({"type": "http.response.body", "body": b": keepalive\n\n", "more_body": True})
        await asyncio.sleep(0.05)


def test_the_server_stops_within_its_bounds_when_nothing_ends_an_open_stream(monkeypatch):
    monkeypatch.setattr(_server, "STOPPING_BOUND", 0.2)
    monkeypatch.setattr(_server, "CONNECTIONS_BOUND", 0.2)

    async def never():
        await asyncio.Event().wait()

    sock = _server.bind_socket(0)
    server = _server.make_server(_endless, [never])
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.02)
        with socket.create_connection(sock.getsockname(), timeout=5) as conn:
            conn.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
            assert conn.recv(4096).startswith(b"HTTP/1.1 200")
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive()
    finally:
        server.force_exit = True
        thread.join(timeout=10)
        sock.close()


def test_the_server_runs_its_stopping_callbacks_before_uvicorns_shutdown(
    app_dir, sessions, monkeypatch
):
    import uvicorn

    seen = []

    async def parent(self, sockets=None):
        seen.append(("uvicorn", sockets))

    async def callback():
        seen.append("callback")

    monkeypatch.setattr(uvicorn.Server, "shutdown", parent)
    app = build_app(port=1, token=TOKEN, static_dir=app_dir, sessions=sessions)
    server = _server.make_server(app, [callback])
    assert server.config.lifespan == "on"
    server.on_stopping.append(callback)
    asyncio.run(server.shutdown(["sock"]))
    assert seen == ["callback", "callback", ("uvicorn", ["sock"])]


def test_serve_hands_its_stopping_callbacks_to_the_server(monkeypatch):
    seen = {}

    class FakeServer:
        def run(self, sockets):
            pass

    def made(app, on_stopping=()):
        seen["on_stopping"] = on_stopping
        return FakeServer()

    monkeypatch.setattr(_server, "make_server", made)
    _server.serve("app", "sock", on_stopping=["stop"])
    assert seen == {"on_stopping": ["stop"]}


def _stand_in_claude(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = REPO_ROOT / "tests" / "webapp" / "agent" / "fake_claude.py"
    script = bin_dir / "claude"
    script.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n', encoding="utf-8")
    script.chmod(0o755)
    return bin_dir


async def _sigint_with_a_card_pending(child, url):
    port = int(url.split("127.0.0.1:", 1)[1].split("/", 1)[0])
    token = url.split("#token=", 1)[1]
    headers = {"Authorization": f"Bearer {token}", "Origin": f"http://127.0.0.1:{port}"}
    base = f"http://127.0.0.1:{port}"
    async with httpx.AsyncClient(base_url=base, headers=headers, timeout=30) as client:
        async with client.stream("POST", "/api/agent/session", json={"tab": "t"}) as response:
            stream = Events(response)
            await stream.next()
            step = {"tool": "Bash", "input": {"command": "ls /elsewhere"}}
            await client.post("/api/agent/prompt", json={"tab": "t", "text": json.dumps([step])})
            await stream.kind("approval")
            started = time.monotonic()
            child.send_signal(signal.SIGINT)
            closed = await stream.kind("closed")
            rest = await stream.rest()
            return stream.seen, closed, rest, started


@pytest.mark.skipif(sys.platform == "win32", reason="SIGINT cannot be sent to a child on Windows")
def test_sigint_ends_the_agent_streams_and_denies_the_card_through_on_stopping(tmp_path, app_dir):
    state = tmp_path / "state"
    state.mkdir()
    bin_dir = _stand_in_claude(tmp_path)
    child = _start_webapp(tmp_path, app_dir, bin_dir, FAKE_CLAUDE_STATE=str(state))
    try:
        url = _first_line(child).strip()
        pending = _sigint_with_a_card_pending(child, url)
        seen, closed, rest, started = asyncio.run(asyncio.wait_for(pending, DEADLINE))
        assert child.wait(timeout=_server.STOPPING_BOUND + 10) == 0
        elapsed = time.monotonic() - started
    finally:
        _stop_group(child)
    assert closed["why"] == "server_stopping"
    assert rest == []
    kinds = [event["kind"] for event in seen]
    assert kinds.index("answered") < kinds.index("refusal") < kinds.index("closed")
    refusal = next(event for event in seen if event["kind"] == "refusal")
    assert refusal["by"] == "closed"
    assert elapsed < _server.STOPPING_BOUND
    (run,) = [json.loads(line) for line in (state / "runs.jsonl").read_text().splitlines()]
    assert not Path(run["scope"]).parent.exists()


def _rendering_app(core, finished):
    from chitragupta.core import tex_engine

    def render():
        result = tex_engine.run(sys.executable, ["-c", "import time; time.sleep(120)"], timeout=120)
        finished.append(result.returncode)
        return result.returncode

    async def app(scope, receive, send):
        if scope["type"] == "lifespan":
            while (await receive())["type"] != "lifespan.shutdown":
                await send({"type": "lifespan.startup.complete"})
            await send({"type": "lifespan.shutdown.complete"})
            return
        code = await asyncio.get_running_loop().run_in_executor(core, render)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": str(code).encode()})

    return app


@contextlib.contextmanager
def _running_server(app, on_stopping):
    sock = _server.bind_socket(0)
    server = _server.make_server(app, on_stopping)
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.02)
        yield server, thread, sock.getsockname()
    finally:
        server.force_exit = True
        thread.join(timeout=10)
        sock.close()


def test_a_stop_ends_a_render_waited_on_by_a_worker_thread_and_does_not_wait_for_it(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from chitragupta.core import tex_engine
    from chitragupta.webapp import serve

    monkeypatch.setattr(_server, "CONNECTIONS_BOUND", 5.0)
    monkeypatch.setattr(tex_engine, "_KILL_TIMEOUT", 2)
    core, finished = ThreadPoolExecutor(max_workers=1), []
    app = _rendering_app(core, finished)
    with _running_server(app, [serve._stop_renders]) as (server, thread, address):
        with socket.create_connection(address, timeout=15) as conn:
            conn.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
            deadline = time.monotonic() + 10
            while not tex_engine._RUNNING and time.monotonic() < deadline:
                time.sleep(0.02)
            assert tex_engine._RUNNING
            started = time.monotonic()
            server.should_exit = True
            thread.join(timeout=15)
            assert not thread.is_alive()
            assert time.monotonic() - started < 10
            assert conn.recv(4096).startswith(b"HTTP/1.1 200")
    core.shutdown(wait=True)
    assert finished and finished[0] != 0
    assert not tex_engine._RUNNING
