"""What a session tells its page: numbered events, live to the one subscriber and replayed to the
next.
"""

from collections.abc import Callable, Iterator

from chitragupta.webapp.agent._approval import Pending
from chitragupta.webapp.agent._event_buffer import EventBuffer
from chitragupta.webapp.agent._model_choice import ModelChoice
from chitragupta.webapp.agent._session_kit import Subscriber
from chitragupta.webapp.agent.adapter import Adapter
from chitragupta.webapp.agent.draft_binding import Binder
from chitragupta.webapp.agent.scope_files import ScopeFile


class PageStream:
    """The part of `Turns` that publishes; `Turns` sets every attribute."""

    adapter: Adapter
    binder: Binder
    models: ModelChoice
    scope_file: ScopeFile
    buffer: EventBuffer
    pending: dict[str, Pending]
    subscriber: Subscriber | None
    turn: int
    running: bool
    resumed: bool
    stopped: bool
    background: tuple[str, ...]
    _seq: Iterator[int]
    _follow: Callable[[], None]

    # In one step with no await: a later event goes to the new subscriber, after its replay.
    def attach(self, after: int = 0) -> Subscriber:
        old, self.subscriber = self.subscriber, Subscriber()
        if old is not None:
            old.put(self._numbered({"kind": "closed", "agent": None, "why": "superseded"}))
            old.end()
        self.subscriber.put(self._numbered(self.session_event()))
        replay = self.buffer.after(after)
        cards = [p.event for p in self.pending.values() if p.event["seq"] > after]
        replay += [card for card in cards if all(card is not e for e in replay)]
        for event in replay:
            self.subscriber.put(event)
        # After the replay: the page drops what is numbered below what it has seen.
        self.tell_models()
        self._follow()
        return self.subscriber

    def tell_models(self) -> None:
        event = self.models.event(fixed=self.turn > 0 or self.resumed)
        if event is not None:
            self.publish(event, keep=False)

    def tell_session(self) -> None:
        self.publish(self.session_event(), keep=False)

    def close_page(self, why: str) -> None:
        if self.subscriber is not None:
            self.subscriber.put(self._numbered({"kind": "closed", "agent": None, "why": why}))
            self.subscriber.end()

    def session_event(self) -> dict:
        note = None if self.stopped else self.adapter.note
        state = "stopped" if self.stopped else "running" if self.running else "idle"
        return {
            "kind": "session",
            "agent": None,
            "session_id": self.adapter.session_id,
            "harness": self.adapter.harness,
            "scope": self.scope_file.first,
            "state": "starting" if note is not None else state,
            "resumed": self.resumed,
            "resume": self.adapter.resume,
            "binding": self.binder.state(),
            "background": bool(self.background),
            **({"note": note} if note is not None else {}),
        }

    def _numbered(self, event: dict) -> dict:
        return {**event, "seq": next(self._seq)}

    def publish(self, event: dict, *, keep: bool = True) -> dict:
        event = self._numbered(event)
        if keep:
            self.buffer.add(event)
        if self.subscriber is not None:
            self.subscriber.put(event)
        return event
