"""uvicorn's own `host` is never used; bind_socket asserts the bound
address is loopback.
"""

import asyncio
import functools
import ipaddress
import logging
import signal
import socket
import sys
import threading
import time
from collections.abc import Awaitable, Callable, Iterable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import uvicorn

LOOPBACK = "127.0.0.1"
# How long every `on_stopping` callback together may take before uvicorn's own shutdown.
STOPPING_BOUND = 20.0
# Then how long uvicorn waits on open connections before cancelling them;
# unset, one stream nothing ended keeps the server up for good.
CONNECTIONS_BOUND = 5.0

log = logging.getLogger(__name__)

OnStopping = Callable[[], Awaitable[object]]


class PortUnavailable(OSError):
    pass


def bind_socket(port: int) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform != "win32":
        # POSIX only: on Windows it lets another process steal a listening port.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((LOOPBACK, port))
    except OSError as exc:
        sock.close()
        raise PortUnavailable(exc.errno, f"port {port} is not available ({exc.strerror})") from exc
    if not ipaddress.ip_address(sock.getsockname()[0]).is_loopback:
        sock.close()
        raise RuntimeError("refusing to serve on a non-loopback address")
    sock.listen()
    return sock


async def _one(callback: OnStopping) -> None:
    try:
        await callback()
    except Exception:
        log.exception("an on_stopping callback failed")


async def run_stopping(callbacks: Iterable[OnStopping], bound: float = STOPPING_BOUND) -> None:
    # Not wait_for: it waits out the cancellation, which a callback may never finish.
    running = asyncio.ensure_future(asyncio.gather(*(_one(c) for c in callbacks)))
    done, _ = await asyncio.wait({running}, timeout=bound)
    if not done:
        running.cancel()
        log.error("the on_stopping callbacks did not finish within %s s", bound)


@functools.cache
def _server_class() -> type:
    import uvicorn

    # uvicorn waits for every open connection before the lifespan's shutdown,
    # and an agent stream stays open while its tab is: these run first.
    class Server(uvicorn.Server):
        def __init__(self, config, on_stopping: Iterable[OnStopping] = ()) -> None:
            super().__init__(config)
            self.on_stopping: list[OnStopping] = list(on_stopping)

        async def shutdown(self, sockets=None) -> None:
            await run_stopping(self.on_stopping, STOPPING_BOUND)
            await super().shutdown(sockets)

    return Server


def make_server(app, on_stopping: Iterable[OnStopping] = ()) -> "uvicorn.Server":
    import uvicorn

    # Pinned so the tests exercise what ships; every client is 127.0.0.1,
    # which uvicorn would otherwise trust for X-Forwarded-*.
    config = uvicorn.Config(
        app,
        http="h11",
        ws="none",
        proxy_headers=False,
        server_header=False,
        access_log=False,
        log_level="warning",
        lifespan="on",
        timeout_graceful_shutdown=CONNECTIONS_BOUND,
    )
    return _server_class()(config, on_stopping)


def _raise_interrupt(_signum, _frame) -> None:
    raise KeyboardInterrupt


def terminate_as_interrupt() -> Any:
    # uvicorn re-raises SIGTERM after shutdown; under the default handler
    # that kills the process before main's cleanup runs.
    return signal.signal(signal.SIGTERM, _raise_interrupt)


def _when_started(server, callback: Callable[[], object]) -> None:
    while not server.started and not server.should_exit:
        time.sleep(0.05)
    if server.started:
        callback()


def serve(
    app,
    sock: socket.socket,
    on_started: Callable[[], object] | None = None,
    on_stopping: Iterable[OnStopping] = (),
) -> None:
    # Not before serving: webbrowser.open blocks for a $BROWSER command,
    # and a browser waiting on its first page would wait on this server.
    server = make_server(app, on_stopping)
    if on_started is not None:
        threading.Thread(target=_when_started, args=(server, on_started), daemon=True).start()
    server.run(sockets=[sock])
