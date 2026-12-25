"""The Codex app-server's JSON-RPC bookkeeping: request ids, and the answers still awaited."""

import asyncio
import contextlib
import itertools
from collections.abc import Awaitable, Callable

from chitragupta.webapp.agent import _codex_checks as checks
from chitragupta.webapp.agent._codex_values import as_text

Write = Callable[[dict], Awaitable[bool]]


class Calls:
    def __init__(self) -> None:
        self._ids = itertools.count(1)
        self._waiting: dict[int, asyncio.Future] = {}

    def next_id(self) -> int:
        return next(self._ids)

    async def call(self, write: Write, method: str, params: dict, timeout: float) -> dict:
        rpc = self.next_id()
        waiting = asyncio.get_running_loop().create_future()
        self._waiting[rpc] = waiting
        sent = await write({"jsonrpc": "2.0", "id": rpc, "method": method, "params": params})
        try:
            if not sent:
                raise checks.Refused(f"Codex did not take the {method} request: it has exited.")
            try:
                response = await asyncio.wait_for(waiting, timeout)
            except TimeoutError:
                raise checks.Refused(f"Codex did not answer {method} in time.") from None
        finally:
            self._waiting.pop(rpc, None)
        if "error" in response:
            said = as_text((response.get("error") or {}).get("message")) or "no reason given"
            raise checks.Refused(f"Codex refused {method}: {said}")
        result = response.get("result")
        return result if isinstance(result, dict) else {}

    def settle(self, message: dict) -> None:
        waiting = self._waiting.get(message.get("id"))
        if waiting is not None and not waiting.done():
            waiting.set_result(message)

    def fail_all(self, code: int) -> None:
        for waiting in self._waiting.values():
            with contextlib.suppress(asyncio.InvalidStateError):
                waiting.set_exception(checks.Refused(f"Codex exited (exit code {code})."))
