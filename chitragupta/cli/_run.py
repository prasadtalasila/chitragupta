"""The shared end of a split command's `main`: build, print, exit.

Prints what the builder returned and nothing it did not: the payload's
final shape is the builder's (#1275 attaches the envelope there).
"""

import sys
from contextlib import AbstractContextManager
from functools import partial

from chitragupta.core import events


def render_event(event: events.Event, *, as_json: bool = False) -> None:
    """A notice's text on the stream it used before the split; stdout is
    the JSON document's alone under `--json`."""
    if event.get("kind") != "notice":
        raise ValueError(f"no renderer for event kind {event.get('kind')!r}")
    stream = sys.stderr if as_json or event["channel"] == "note" else sys.stdout
    stream.write(f"{event['text']}\n")
    stream.flush()


def notices(*, as_json: bool = False) -> AbstractContextManager[None]:
    return events.sink(partial(render_event, as_json=as_json))
