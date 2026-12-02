import asyncio
import json

import httpx

from tests.document_schemas import mismatch

WAIT = 20


class _Body(httpx.AsyncByteStream):
    def __init__(self, chunks, disconnect, task):
        self._chunks, self._disconnect, self._task = chunks, disconnect, task

    async def __aiter__(self):
        while (chunk := await self._chunks.get()) is not None:
            yield chunk

    async def aclose(self):
        self._disconnect.set()
        await asyncio.wait({self._task}, timeout=WAIT)


class StreamingTransport(httpx.AsyncBaseTransport):
    def __init__(self, app):
        self.app = app

    async def handle_async_request(self, request):
        body = await request.aread()
        chunks, disconnect = asyncio.Queue(), asyncio.Event()
        started = asyncio.get_running_loop().create_future()
        received = False

        async def receive():
            nonlocal received
            if not received:
                received = True
                return {"type": "http.request", "body": body, "more_body": False}
            await disconnect.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            if message["type"] == "http.response.start":
                started.set_result(message)
                return
            if message.get("body"):
                chunks.put_nowait(message["body"])
            if not message.get("more_body", False):
                chunks.put_nowait(None)

        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": request.method,
            "headers": [(name.lower(), value) for name, value in request.headers.raw],
            "scheme": "http",
            "path": request.url.path,
            "raw_path": request.url.raw_path.split(b"?")[0],
            "query_string": request.url.query,
            "server": (request.url.host, request.url.port),
            "client": ("127.0.0.1", 50000),
            "root_path": "",
        }
        task = asyncio.create_task(self.app(scope, receive, send))
        await asyncio.wait({started, task}, return_when=asyncio.FIRST_COMPLETED)
        if not started.done():
            task.result()
        message = started.result()
        return httpx.Response(
            message["status"], headers=message["headers"], stream=_Body(chunks, disconnect, task)
        )


class Events:
    def __init__(self, response):
        self.response = response
        self.seen = []
        self._lines = response.aiter_lines()

    async def next(self):
        fields = {}
        while True:
            line = await asyncio.wait_for(anext(self._lines), WAIT)
            if line == "" and fields:
                break
            if line.startswith(":") or not line:
                continue
            name, _, value = line.partition(": ")
            fields[name] = value
        event = json.loads(fields["data"])
        assert fields["event"] == event["kind"]
        assert fields["id"] == str(event["seq"])
        assert mismatch(event, "webapp agent-event") is None
        self.seen.append(event)
        return event

    async def rest(self):
        return [line async for line in self._lines if line]

    async def until(self, done):
        found = []
        while True:
            event = await self.next()
            found.append(event)
            if done(event):
                return found

    async def kind(self, kind):
        found = await self.until(lambda event: event["kind"] == kind)
        return found[-1]


class Clock:
    def __init__(self):
        self.now = 0.0
        self._waiting = []

    async def sleep(self, seconds):
        future = asyncio.get_running_loop().create_future()
        self._waiting.append((self.now + seconds, future))
        await future

    def advance(self, seconds):
        self.now += seconds
        for due, future in self._waiting:
            if due <= self.now and not future.done():
                future.set_result(None)
        self._waiting = [(d, f) for d, f in self._waiting if not f.done()]
