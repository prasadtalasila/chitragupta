"""A standard-library client for an `opencode serve` on `127.0.0.1`: JSON
requests with HTTP basic auth, and the event stream, read by one thread
that hands each event to the loop. Closing the stream ends its thread."""

import asyncio
import base64
import contextlib
import http.client
import json
import socket
import threading
from collections.abc import Callable

HOST = "127.0.0.1"
USER = "opencode"
CALL_TIMEOUT = 60.0
OPEN_TIMEOUT = 30.0
SHUT_WAIT = 0.5


class HttpError(Exception):
    def __init__(self, method: str, path: str, status: int) -> None:
        super().__init__(f"{method} {path} answered {status}")
        self.status = status


class Client:
    def __init__(self, port: int, password: str) -> None:
        self.port = port
        token = base64.b64encode(f"{USER}:{password}".encode()).decode("ascii")
        self._auth = {"Authorization": f"Basic {token}"}

    def connect(
        self, method: str, path: str, body: object, timeout: float
    ) -> tuple[http.client.HTTPConnection, http.client.HTTPResponse]:
        headers = {**self._auth, "Accept": "application/json, text/event-stream"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        connection = http.client.HTTPConnection(HOST, self.port, timeout=timeout)
        try:
            connection.request(method, path, body=data, headers=headers)
            response = connection.getresponse()
        except BaseException:
            connection.close()
            raise
        if response.status >= 400:
            connection.close()
            raise HttpError(method, path, response.status)
        return connection, response

    def request(
        self, method: str, path: str, body: object = None, timeout: float = CALL_TIMEOUT
    ) -> object:
        """The answer's JSON, `None` when it is empty; raises `HttpError`,
        `OSError` or `ValueError`."""
        connection, response = self.connect(method, path, body, timeout)
        try:
            text = response.read()
        finally:
            connection.close()
        return json.loads(text) if text.strip() else None

    async def call(
        self, method: str, path: str, body: object = None, timeout: float = CALL_TIMEOUT
    ) -> object:
        return await asyncio.to_thread(self.request, method, path, body, timeout)


class Events:
    """`GET /event`, each event's JSON handed to `deliver` on the loop
    (`None` for one that is not JSON), and `ended` called once if the
    stream ends before `close`."""

    def __init__(
        self,
        client: Client,
        deliver: Callable[[object], object],
        ended: Callable[[], object],
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> None:
        self._client, self._deliver, self._ended = client, deliver, ended
        self._loop = loop or asyncio.get_running_loop()
        self._connection: http.client.HTTPConnection | None = None
        self._thread: threading.Thread | None = None
        self._closed = False

    @property
    def reading(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def open(self, timeout: float = OPEN_TIMEOUT) -> None:
        self._connection, response = self._client.connect("GET", "/event", None, timeout)
        self._connection.sock.settimeout(None)
        self._thread = threading.Thread(target=self._read, args=(response,), daemon=True)
        self._thread.start()

    def _hand(self, callback: Callable, *args: object) -> bool:
        try:
            self._loop.call_soon_threadsafe(callback, *args)
        except RuntimeError:
            return False
        return True

    def _read(self, response: http.client.HTTPResponse) -> None:
        data: list[bytes] = []
        try:
            while line := response.readline():
                line = line.rstrip(b"\r\n")
                if line.startswith(b"data:"):
                    data.append(line[5:].removeprefix(b" "))
                elif not line and data:
                    if not self._hand(self._deliver, _parsed(b"\n".join(data))):
                        return
                    data = []
        # A shut socket surfaces as any of several errors, by when it lands.
        except Exception:  # noqa: BLE001
            pass
        if not self._closed:
            self._hand(self._ended)

    def join(self, timeout: float) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def close(self) -> None:
        self._closed = True
        connection = self._connection
        if connection is None:
            return
        sock = connection.sock
        # Shut, not closed, while the thread reads: closing races its reads.
        with contextlib.suppress(OSError):
            sock.shutdown(socket.SHUT_RDWR)
        self.join(SHUT_WAIT)
        # Windows' shutdown leaves a blocked read waiting; closing the handle
        # ends it there. The thread no longer reads through the detached socket.
        if self.reading:
            with contextlib.suppress(OSError):
                socket.close(sock.detach())
            self.join(OPEN_TIMEOUT)
        # Closing the response waits on the lock a blocked read holds.
        if not self.reading:
            connection.close()


def _parsed(data: bytes) -> object:
    try:
        return json.loads(data)
    except ValueError:
        return None
