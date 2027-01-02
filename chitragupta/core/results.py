"""A builder's result as its caller gets it, the CLI and the webapp alike: the payload with the
envelope and the notes.
"""

import functools
import inspect
import sys
from collections.abc import Callable, Hashable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, nullcontext
from contextvars import ContextVar
from typing import Any, Literal, TypedDict

from chitragupta.core import envelope, events, failures
from chitragupta.core.invocation import Invocation
from chitragupta.core.policy import draft_paths, guard, scope
from chitragupta.core.refusals import Refusal

NOTES = "notes"
ENVELOPE_KEYS = ("verb", "command", "version", NOTES)

# Passed to a builder that declares them, never typed arguments.
SUPPLIED = ("envelope", "notes")

# A builder that installs its caller's sink itself: it is wrapped, so the notes are collected under
# its own sink too.
ON_EVENT = "on_event"


class Noted(TypedDict):
    notes: list[str]


# A JSON Lines stream's line for an exception no refusal names.
class ErrorLine(TypedDict):
    kind: Literal["error"]
    message: str


# scripts/gen_schemas.py writes this as the field's description.
PRE_RENDERED = "Lines for a person, not data: the wording may change in any release."


# Every `Refusal.REASON`; tests/core/test_refusals.py pins the two together.
Reason = Literal[
    "refused",
    "not_found",
    "outside_project",
    "usage",
    "conflict",
    "tool_missing",
    "writer_busy",
    "command_removed",
    "no_ledger",
    "stale_ledger",
    "unreadable_ledger",
    "write_scope",
    "not_written",
    "record_unreadable",
]

# The webapp's own refusals, raised outside a builder. Kept apart from `Reason`, which is the
# published contract of `--json`.
RouteReason = Literal[Reason, "busy", "queue_full", "stopped", "changed"]


class RefusalBody(TypedDict):
    reason: Reason
    message: str
    exit_code: int


class RouteRefusalBody(TypedDict):
    reason: RouteReason
    message: str
    exit_code: int


# A webapp route's refusal raised with no envelope: a read route has no verb to name.
class RouteRefusal(TypedDict):
    refusal: RouteRefusalBody


class RefusalDocument(envelope.Envelope):
    refusal: RefusalBody
    notes: list[str]


REGISTRY: dict[str, list[Callable[..., Any]]] = {}

# One per verb, shared by its builders.
INVOCATIONS: dict[str, Invocation] = {}

# A JSON Lines verb's event union, which its schema describes.
EVENTS: dict[str, Any] = {}


# Per call, not per process: the webapp runs many calls in one process.
_SEEN: ContextVar[set[Hashable] | None] = ContextVar("chitragupta_once", default=None)
_OUTSIDE: set[Hashable] = set()


@contextmanager
def calling() -> Iterator[None]:
    """A nested scope shares the outer one's."""
    if _SEEN.get() is not None:
        yield
        return
    token = _SEEN.set(set())
    try:
        yield
    finally:
        _SEEN.reset(token)


def once(key: Hashable) -> bool:
    """Outside any call, the first time in this process."""
    seen = _SEEN.get()
    if seen is None:
        fresh = key not in _OUTSIDE
        _OUTSIDE.add(key)
        return fresh
    if key in seen:
        return False
    seen.add(key)
    return True


def noted(payload: Mapping[str, object], notes: list[str]) -> dict:
    if NOTES in payload:
        raise ValueError(f"The payload already carries {NOTES!r}, which the envelope adds.")
    return {**payload, NOTES: list(notes)}


def _collect(notes: list[str], outer: events.OnEvent) -> events.OnEvent:
    def forward(event: events.Event) -> None:
        if event.get("kind") == "notice" and event.get("channel") == "note":
            notes.append(str(event["text"]))
        outer(event)

    return forward


def refusal_document(exc: Refusal) -> RefusalDocument:
    if exc.envelope is None:
        raise ValueError(f"{type(exc).__name__} was raised outside a builder: no envelope.")
    body = RefusalBody(reason=exc.REASON, message=str(exc), exit_code=exc.exit_code)
    return RefusalDocument(**exc.envelope, refusal=body, notes=list(exc.notes))


def _envelope(invocation: Invocation, bound: inspect.BoundArguments) -> envelope.Envelope:
    bound.apply_defaults()
    return envelope.envelope(invocation.verb, invocation.command(bound.arguments))


def _roots() -> draft_paths.Roots:
    from chitragupta.core import config

    return draft_paths.Roots(
        config.PROJECT_ROOT,
        config.DRAFTS_DIR,
        config.DOSSIERS_DIR,
        config.RENDERED_DIR,
        config.REVIEW_DIR,
    )


def _scoped(write_scope: scope.Scope | None) -> AbstractContextManager[None]:
    return nullcontext() if write_scope is None else scope.override(write_scope)


def envelope_of(built: Callable[..., Any], *args: Any, **kwargs: Any) -> envelope.Envelope:
    """Before it runs."""
    verb = next(verb for verb, found in REGISTRY.items() if built in found)
    return _envelope(INVOCATIONS[verb], inspect.signature(built).bind(*args, **kwargs))


def verb_of(fn: Callable[..., Any] | None) -> str | None:
    while fn is not None:
        verb = next((verb for verb, found in REGISTRY.items() if fn in found), None)
        if verb is not None:
            return verb
        fn = getattr(fn, "__wrapped__", None)
    return None


def slow(fn: Callable[..., Any]) -> bool:
    verb = verb_of(fn)
    return verb is not None and INVOCATIONS[verb].slow


def refused(exc: Refusal, built: Callable[..., Any], *args: Any, **kwargs: Any) -> Refusal:
    """With the envelope `built` would give these arguments."""
    exc.envelope = envelope_of(built, *args, **kwargs)
    return exc


def collecting_sink(notes: list[str]) -> AbstractContextManager[None]:
    return events.sink(_collect(notes, events.current()))


def _collecting(
    notes: list[str], public: inspect.Signature, args: tuple, kwargs: dict
) -> tuple[tuple, dict]:
    if ON_EVENT not in public.parameters:
        return args, kwargs
    bound = public.bind(*args, **kwargs)
    bound.apply_defaults()
    bound.arguments[ON_EVENT] = _collect(notes, bound.arguments[ON_EVENT])
    return bound.args, bound.kwargs


def command(
    invocation: Invocation, *, events: Any = None
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Registers a builder and returns it wrapped: its payload gains the envelope and ends with
    `notes`, and a refusal raised inside leaves carrying both.
    The scope guard admits the bound arguments before the builder runs. `write_scope`, which no
    builder declares, is an argument, since a context variable a route sets would not follow the
    call onto an executor thread.
    """
    verb = invocation.verb
    if INVOCATIONS.setdefault(verb, invocation) is not invocation:
        raise ValueError(f"{verb!r} already has another invocation.")
    if events is not None:
        EVENTS[verb] = events

    def decorate(build: Callable[..., Any]) -> Callable[..., Any]:
        signature = inspect.signature(build)
        supplied = [name for name in SUPPLIED if name in signature.parameters]
        public = signature.replace(
            parameters=[p for name, p in signature.parameters.items() if name not in SUPPLIED]
        )

        @functools.wraps(build)
        def built(*args: Any, write_scope: scope.Scope | None = None, **kwargs: Any) -> dict:
            bound = public.bind(*args, **kwargs)
            env = _envelope(invocation, bound)
            notes: list[str] = []
            values = {"envelope": env, "notes": notes}
            args, kwargs = _collecting(notes, public, args, kwargs)
            with _scoped(write_scope), collecting_sink(notes), calling():
                try:
                    with guard.admit(verb, bound.arguments, _roots):
                        payload = build(
                            *args, **kwargs, **{name: values[name] for name in supplied}
                        )
                except Refusal as exc:
                    exc.envelope, exc.notes = env, tuple(notes)
                    raise
                except (OSError, UnicodeDecodeError) as exc:
                    known = failures.explained(exc)
                    if known is None:
                        raise
                    known.envelope, known.notes = env, tuple(notes)
                    raise known from exc
            if "envelope" not in supplied:
                payload = envelope.enveloped(env, payload)
            return noted(payload, notes)

        built.__signature__ = public  # type: ignore[attr-defined]
        REGISTRY.setdefault(verb, []).append(built)
        return built

    return decorate


def unprinted(builder: Callable[..., Any]) -> tuple[str, ...]:
    """The keys `builder`'s module lists as not yet printed, one list for all its builders."""
    return getattr(sys.modules[builder.__module__], "NOT_YET_PRINTED", ())


def printed(payload: Mapping[str, Any], hidden: tuple[str, ...]) -> Any:
    """`payload` without the keys a verb has not yet printed; a route returns the same, so it equals
    the CLI's stdout.
    """
    if not hidden:
        return payload
    return {key: value for key, value in payload.items() if key not in hidden}
