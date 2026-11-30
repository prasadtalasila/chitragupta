"""The shared end of a split command's `main`: build, print, exit.

Prints what the builder returned and nothing it did not: the payload's
final shape is the builder's (#1275 attaches the envelope there).
"""

import json
import sys
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from functools import partial
from typing import Any, TextIO

from chitragupta.core import events
from chitragupta.core.refusals import Refusal
from chitragupta.core.verdicts import exit_code

Style = tuple[str, str]
DEFAULT_STYLE: Style = ("", "stderr")


def stream(name: str) -> TextIO:
    # Looked up per call, not bound at import: tests and redirects swap them.
    return sys.stdout if name == "stdout" else sys.stderr


def _line(event: events.Event, as_json: bool) -> tuple[TextIO, str]:
    kind = event.get("kind")
    if kind == "interrupted":
        # From the parse pools' Ctrl+C guard, which sync and enrich share.
        return sys.stderr, (
            f"\n  interrupted -- {event['detail']}. Work already finished is kept; "
            "re-run to continue."
        )
    if kind != "notice":
        raise ValueError(f"no renderer for event kind {kind!r}")
    stream = sys.stderr if as_json or event["channel"] == "note" else sys.stdout
    return stream, str(event["text"])


def render_event(event: events.Event, *, as_json: bool = False) -> None:
    """A notice's text on the stream it used before the split; stdout is
    the JSON document's alone under `--json`."""
    stream, text = _line(event, as_json)
    stream.write(f"{text}\n")
    stream.flush()


Progress = Mapping[str, Callable[[events.Event], None]]


def notices(
    *, as_json: bool = False, progress: Progress | None = None
) -> AbstractContextManager[None]:
    """`progress` prints a command's own event kinds as they arrive; every
    other event goes to `render_event`."""
    if not progress:
        return events.sink(partial(render_event, as_json=as_json))

    def show(event: events.Event) -> None:
        handler = progress.get(str(event.get("kind")))
        if handler is None:
            render_event(event, as_json=as_json)
        else:
            handler(event)

    return events.sink(show)


def refusal_style(exc: Refusal, table: Mapping[type, Style]) -> Style:
    return next((table[cls] for cls in type(exc).__mro__ if cls in table), DEFAULT_STYLE)


def print_refusal(exc: Refusal, table: Mapping[type, Style]) -> int:
    prefix, name = refusal_style(exc, table)
    print(f"{prefix}{exc}", file=stream(name))
    return exc.exit_code


def printed(payload: Mapping[str, Any], hidden: tuple[str, ...]) -> Any:
    if not hidden:
        return payload
    return {key: value for key, value in payload.items() if key not in hidden}


def run(
    verb: str,
    build: Callable[[], Mapping[str, Any]],
    render_text: Callable[[Any], str],
    *,
    as_json: bool = False,
    refusals: Mapping[type, Style] | None = None,
    json_options: Mapping[str, Any] | None = None,
    catch: tuple[type[Refusal], ...] = (Refusal,),
    not_yet_printed: tuple[str, ...] = (),
    progress: Progress | None = None,
) -> int:
    """`verb` is the help-tree path `core/verdicts.py` keys its table by.

    `catch` narrows the refusals printed as a line to the ones the command
    raises itself, so any other still leaves as it did before the split.
    """
    with notices(as_json=as_json, progress=progress):
        try:
            payload = build()
        except catch as exc:
            return print_refusal(exc, refusals or {})
    if as_json:
        print(json.dumps(printed(payload, not_yet_printed), indent=2, **(json_options or {})))
    else:
        sys.stdout.write(render_text(payload))
    return exit_code(verb, payload)
