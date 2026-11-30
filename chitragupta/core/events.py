"""How progress and notes leave the core without a `print`: `emit` to the sink.

Every `cli/` entry point installs a sink that prints; with none, an event
is dropped. Standard library only.
"""

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal, TypedDict


class Notice(TypedDict):
    kind: Literal["notice"]
    channel: Literal["report", "note"]
    text: str


# From the parse pools' Ctrl+C guard, which sync and enrich share.
class Interrupted(TypedDict):
    kind: Literal["interrupted"]
    detail: str


Event = Mapping[str, object]
OnEvent = Callable[[Event], None]


def ignore(_event: Event) -> None:
    pass


# A context variable, so two threads or two asyncio tasks (two webapp
# requests) never see each other's sink. It does not follow a call into a
# ThreadPoolExecutor thread: emit only from the thread that installed it.
_SINK: ContextVar[OnEvent] = ContextVar("chitragupta_event_sink", default=ignore)


def emit(event: Event) -> None:
    _SINK.get()(event)


def current() -> OnEvent:
    return _SINK.get()


def report(text: str) -> None:
    emit(Notice(kind="notice", channel="report", text=text))


def note(text: str) -> None:
    emit(Notice(kind="notice", channel="note", text=text))


@contextmanager
def sink(on_event: OnEvent) -> Iterator[None]:
    token = _SINK.set(on_event)
    try:
        yield
    finally:
        _SINK.reset(token)
