"""What a session hands its routes: the stream's subscriber, and the refusals the routes answer
with.
"""

import asyncio


class NoRequest(LookupError):
    pass


class NotOffered(ValueError):
    pass


class NoReading(LookupError):
    pass


class Saving(RuntimeError):
    pass


class Busy(RuntimeError):
    pass


class Checking(Busy):
    """The turn is over, and its reply is not checked yet."""


class NotListed(ValueError):
    pass


class ChoiceFixed(ValueError):
    pass


class CardMoved(RuntimeError):
    pass


class DraftBound(RuntimeError):
    pass


class SummaryRuns(RuntimeError):
    pass


class RewriteRuns(RuntimeError):
    pass


class HandingOver(RuntimeError):
    pass


class Starting(Busy):
    pass


class Working(RuntimeError):
    pass


class Subscriber:
    def __init__(self) -> None:
        self._queue: asyncio.Queue = asyncio.Queue()

    def put(self, event: dict) -> None:
        self._queue.put_nowait(event)

    def end(self) -> None:
        self._queue.put_nowait(None)

    async def get(self) -> dict | None:
        return await self._queue.get()
