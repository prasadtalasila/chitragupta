"""What a session tells its page: numbered events, live to the one subscriber and replayed to the
next.
"""

import itertools
from collections.abc import Iterable

from chitragupta.webapp.agent._event_buffer import EventBuffer
from chitragupta.webapp.agent._session_kit import Subscriber


class Page:
    def __init__(self) -> None:
        self._seq = itertools.count(1)
        self.buffer = EventBuffer()
        self.subscriber: Subscriber | None = None

    # In one step with no await: a later event goes to the new subscriber, after its replay.
    def attach(self, after: int, first: dict, cards: Iterable[dict]) -> Subscriber:
        self.close("superseded")
        self.subscriber = Subscriber()
        self.subscriber.put(self._numbered(first))
        replay = self.buffer.after(after)
        waiting = [card for card in cards if card["seq"] > after]
        replay += [card for card in waiting if all(card is not e for e in replay)]
        for event in replay:
            self.subscriber.put(event)
        return self.subscriber

    def close(self, why: str) -> None:
        if self.subscriber is not None:
            self.subscriber.put(self._numbered({"kind": "closed", "agent": None, "why": why}))
            self.subscriber.end()

    def clear(self) -> None:
        self.buffer = EventBuffer()

    def _numbered(self, event: dict) -> dict:
        return {**event, "seq": next(self._seq)}

    def publish(self, event: dict, *, keep: bool = True) -> dict:
        event = self._numbered(event)
        if keep:
            self.buffer.add(event)
        if self.subscriber is not None:
            self.subscriber.put(event)
        return event

    def replace(self, event: dict) -> None:
        """In place of the earlier events with its id, so a later page is told once."""
        self.buffer.drop(event["kind"], event["id"])
        self.publish(event)
