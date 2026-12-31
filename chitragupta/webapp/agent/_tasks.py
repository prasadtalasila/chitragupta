"""The work a session's end waits for."""

import asyncio
from collections.abc import Coroutine, Iterator
from typing import Any


class Tasks:
    def __init__(self) -> None:
        self._running: set[asyncio.Task] = set()

    def start(self, work: Coroutine[Any, Any, Any]) -> asyncio.Task:
        task = asyncio.create_task(work)
        self._running.add(task)
        task.add_done_callback(self._running.discard)
        return task

    def __iter__(self) -> Iterator[asyncio.Task]:
        return iter(tuple(self._running))
