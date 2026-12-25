"""The shared end of a split command's `main`: build, print, exit. Prints what the builder returned
and nothing else: the payload's final shape is the builder's.
"""

import json
import os
import signal
import sys
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from functools import partial
from typing import Any, TextIO

from chitragupta.core import events
from chitragupta.core.results import printed
from chitragupta.core.refusals import EnvironmentRefused, NotFound, Refusal, WriteScopeRefused
from chitragupta.core.verdicts import exit_code

Style = tuple[str, str]
DEFAULT_STYLE: Style = ("", "stderr")
# The layers whose dispatcher prints a `NoLedger` a verb lets through, how, and the code it exits
# with, whatever the raise site passed.
DISPATCHING = ("draft", "review")
DISPATCHED_STYLE: Style = ("[error] ", "stderr")
DISPATCHED_EXIT = 1
# `config_path.require_files`'s refusal: bad usage, so one bare stderr line
# per path whatever the verb prints its other refusals as. Exactly
# `NotFound`: a subclass with exit code 2 is a refusal of its own.
BAD_PATH_EXIT = 2


def stream(name: str) -> TextIO:
    # Looked up per call, not bound at import: tests and redirects swap them.
    return sys.stdout if name == "stdout" else sys.stderr


def _line(event: events.Event, as_json: bool) -> tuple[TextIO, str]:
    kind = event.get("kind")
    if kind == "interrupted":
        return sys.stderr, (
            f"\n  interrupted -- {event['detail']}. Work already finished is kept; "
            "re-run to continue."
        )
    if kind != "notice":
        raise ValueError(f"no renderer for event kind {kind!r}")
    stream = sys.stderr if as_json or event["channel"] == "note" else sys.stdout
    return stream, str(event["text"])


def render_event(event: events.Event, *, as_json: bool = False) -> None:
    """Under `--json` stdout is the JSON document's alone."""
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
    if type(exc) is NotFound and exc.exit_code == BAD_PATH_EXIT:  # pylint: disable=unidiomatic-typecheck
        return DEFAULT_STYLE
    return next((table[cls] for cls in type(exc).__mro__ if cls in table), DEFAULT_STYLE)


def print_refusal(exc: Refusal, table: Mapping[type, Style], *, as_json: bool = False) -> int:
    """Under `--json` the sentence goes to stderr, with the refusal document alone on stdout."""
    from chitragupta.core.results import refusal_document

    document = refusal_document(exc) if as_json else None
    prefix, name = refusal_style(exc, table)
    print(f"{prefix}{exc}", file=sys.stderr if as_json else stream(name))
    if document is not None:
        print(json.dumps(document, indent=2))
    return exc.exit_code


def _left_to_dispatcher() -> type[Refusal]:
    from chitragupta.core.corpus.ledger_refusals import NoLedger

    return NoLedger


def dispatched(exc: BaseException, as_json: bool, layer: str) -> bool:
    """Under `--json`, a refusal the verb leaves to its dispatcher, which
    has no `--json` to honour, so the verb prints it with its document; and
    the scope guard's refusal in every mode, which no dispatcher prints."""
    if isinstance(exc, WriteScopeRefused):
        return True
    return as_json and layer in DISPATCHING and isinstance(exc, _left_to_dispatcher())


def print_dispatched(exc: Refusal, *, as_json: bool = True) -> int:
    if isinstance(exc, WriteScopeRefused):
        return print_refusal(exc, {}, as_json=as_json)
    exc.exit_code = DISPATCHED_EXIT
    return print_refusal(exc, {Refusal: DISPATCHED_STYLE}, as_json=True)


def with_dispatched(table: Mapping[type, Style], as_json: bool) -> dict[type, Style]:
    guarded = {WriteScopeRefused: DEFAULT_STYLE, **table}
    return {_left_to_dispatcher(): DISPATCHED_STYLE, **guarded} if as_json else guarded


def complain(text: object) -> None:
    print(text, file=sys.stderr)


def print_document(payload: Mapping[str, Any], **options: Any) -> None:
    print(json.dumps(payload, indent=2, **options))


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
    shown_by: str | None = None,
) -> int:
    """`verb` is the help-tree path `core/verdicts.py` keys its table by. `catch` narrows which
    refusals print as a line; any other propagates. `shown_by` names the `progress` kind that prints
    the `--json` document as it arrives, so a refusal after it prints no second one.
    """
    shown: list[events.Event] = []
    if shown_by is not None and progress:
        progress = {**progress, shown_by: _recording(progress[shown_by], shown)}
    with notices(as_json=as_json, progress=progress):
        try:
            payload = build()
        except (*catch, WriteScopeRefused, EnvironmentRefused) as exc:
            return print_refusal(exc, refusals or {}, as_json=as_json and not shown)
        except Refusal as exc:
            if not dispatched(exc, as_json and not shown, verb.split()[0]):
                raise
            return print_dispatched(exc)
    if not as_json:
        sys.stdout.write(render_text(payload))
    elif shown_by is None:
        print_document(printed(payload, not_yet_printed), **(json_options or {}))
    return exit_code(verb, payload)


def _recording(
    handler: Callable[[events.Event], None], shown: list[events.Event]
) -> Callable[[events.Event], None]:
    def record(event: events.Event) -> None:
        shown.append(event)
        handler(event)

    return record


# What a shell reports for a run ended by SIGINT, as the pools' guard exits.
EXIT_INTERRUPTED = 130


@contextmanager
def _sigint_held() -> Iterator[None]:
    # A SIGINT inside the write would run the pools' guard with stdout's buffer locked, and its
    # `interrupted` line would fail as a reentrant write.
    mask = getattr(signal, "pthread_sigmask", None)
    if mask is None:
        yield
        return
    previous = mask(signal.SIG_BLOCK, {signal.SIGINT})
    try:
        yield
    finally:
        mask(signal.SIG_SETMASK, previous)


_WRITING = threading.local()


def write_line(line: Mapping[str, Any]) -> None:
    """One write, flushed, so a signal handler cannot split it and a pipe reader gets it at once."""
    text = json.dumps(line) + "\n"
    # The mask is per thread: with a pool running, the kernel may hand SIGINT to another thread and
    # the guard still runs inside this flush, so its line goes to the descriptor itself.
    if getattr(_WRITING, "busy", False):
        os.write(sys.stdout.fileno(), text.encode("utf-8"))
        return
    with _sigint_held():
        _WRITING.busy = True
        try:
            sys.stdout.write(text)
            sys.stdout.flush()
        finally:
            _WRITING.busy = False


def write_event(event: events.Event) -> None:
    write_line({"kind": event["kind"], **event})


def _error_line(exc: Exception) -> None:
    from chitragupta.core.results import ErrorLine

    write_line(ErrorLine(kind="error", message=f"{type(exc).__name__}: {exc}"))


@contextmanager
def _break_interrupts() -> Iterator[None]:
    """Windows' Ctrl-Break, which the webapp sends a job's group for Stop,
    ends the run as SIGINT does: the `interrupted` line and 130."""
    sig = getattr(signal, "SIGBREAK", None)
    previous = None if sig is None else signal.signal(sig, signal.default_int_handler)
    try:
        yield
    finally:
        if previous is not None:
            signal.signal(sig, previous)


def run_lines(
    build: Callable[..., Mapping[str, Any]],
    options: Mapping[str, Any],
    refusals: Mapping[type, Style],
) -> int:
    """A `start` line, every event as it is emitted, then exactly one terminal line. Only the
    refusals in `refusals` are a `refusal` line; any other exception is an `error` line and
    propagates.
    """
    from chitragupta.core.results import envelope_of, refusal_document

    start = envelope_of(build, **options)
    write_line({"kind": "start", **start})
    try:
        with _break_interrupts():
            payload = build(**options, on_event=write_event)
    except KeyboardInterrupt:
        write_line({"kind": "interrupted", "detail": "stopped by SIGINT"})
        return EXIT_INTERRUPTED
    except Refusal as exc:
        if not isinstance(exc, (*refusals, WriteScopeRefused, EnvironmentRefused)):
            _error_line(exc)
            raise
        print(f"{refusal_style(exc, refusals)[0]}{exc}", file=sys.stderr)
        write_line({"kind": "refusal", **refusal_document(exc)})
        return exc.exit_code
    except Exception as exc:
        _error_line(exc)
        raise
    write_line({"kind": "result", **payload})
    return exit_code(start["verb"], payload)
