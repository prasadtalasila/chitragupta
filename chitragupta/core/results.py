"""A builder's result as its caller gets it, the CLI and the webapp alike:
the payload with the envelope and the notes (#1275). Standard library only."""

import functools
import inspect
from collections.abc import Callable, Hashable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, nullcontext
from contextvars import ContextVar
from typing import Any, Literal, TypedDict

from chitragupta.core import envelope, events
from chitragupta.core.invocation import Invocation
from chitragupta.core.policy import draft_paths, guard, scope
from chitragupta.core.refusals import Refusal

NOTES = "notes"
ENVELOPE_KEYS = ("verb", "command", "version", NOTES)

# Passed to a builder that declares them, never typed arguments: `envelope`
# to one that places the fields itself, `notes` to one that files a copy.
SUPPLIED = ("envelope", "notes")

# A builder that installs its caller's sink itself: it is wrapped, so the
# notes are collected under the builder's own sink too.
ON_EVENT = "on_event"


class Noted(TypedDict):
    notes: list[str]


# A JSON Lines stream's line for an exception no refusal names (#1275 E1).
class ErrorLine(TypedDict):
    kind: Literal["error"]
    message: str


# `Annotated[str, PRE_RENDERED]` marks a field whose text is for a person;
# scripts/gen_schemas.py writes this as the field's description (#1276 Q7).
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


class RefusalBody(TypedDict):
    reason: Reason
    message: str
    exit_code: int


# A webapp route's refusal raised with no envelope: a read route has no verb to name.
class RouteRefusal(TypedDict):
    refusal: RefusalBody


class RefusalDocument(envelope.Envelope):
    refusal: RefusalBody
    notes: list[str]


REGISTRY: dict[str, list[Callable[..., Any]]] = {}

# One per verb, shared by its builders, so the parser check (#1275 F4) has
# one declaration to compare each leaf with.
INVOCATIONS: dict[str, Invocation] = {}

# A JSON Lines verb's event union, which its schema describes (#1276 B1).
EVENTS: dict[str, Any] = {}


# The keys `once` has seen in the current builder call. Per call, not per
# process: the webapp runs many calls in one process, the CLI one per run.
_SEEN: ContextVar[set[Hashable] | None] = ContextVar("chitragupta_once", default=None)
_OUTSIDE: set[Hashable] = set()


@contextmanager
def calling() -> Iterator[None]:
    """One call's scope for `once`; a nested scope shares the outer one's."""
    if _SEEN.get() is not None:
        yield
        return
    token = _SEEN.set(set())
    try:
        yield
    finally:
        _SEEN.reset(token)


def once(key: Hashable) -> bool:
    """True the first time `key` is seen in this call; outside any call,
    the first time in this process, as before calls had a scope."""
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
    """`payload` with `notes` last."""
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
    """What `--json` prints for a refusal, and the webapp's error body."""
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
    """The envelope `built` gives these arguments, before it runs."""
    verb = next(verb for verb, found in REGISTRY.items() if built in found)
    return _envelope(INVOCATIONS[verb], inspect.signature(built).bind(*args, **kwargs))


def slow(fn: Callable[..., Any]) -> bool:
    """Whether `fn`, or a builder it wraps, belongs to a verb marked slow."""
    while fn is not None:
        verb = next((verb for verb, found in REGISTRY.items() if fn in found), None)
        if verb is not None:
            return INVOCATIONS[verb].slow
        fn = getattr(fn, "__wrapped__", None)
    return False


def refused(exc: Refusal, built: Callable[..., Any], *args: Any, **kwargs: Any) -> Refusal:
    """`exc`, raised before `built` ran, with the envelope `built` gives
    these arguments."""
    exc.envelope = envelope_of(built, *args, **kwargs)
    return exc


def _collecting_sink(notes: list[str]) -> AbstractContextManager[None]:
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
    """Registers a builder under `invocation`'s verb and returns it wrapped:
    its payload gains the envelope (placed by the builder when it takes
    `envelope`), `command` built by `invocation` from the bound arguments,
    and ends with `notes`, each note the caller's sink also receives. A
    refusal raised inside leaves carrying the envelope and the notes.
    `events` is the union a JSON Lines verb prints a line for.

    The scope guard admits the bound arguments before the builder runs. The
    wrapper's keyword-only `write_scope`, which no builder declares, sets
    the scope for the call: an argument, since a context variable a route
    sets would not follow the call onto an executor thread."""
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
            with _scoped(write_scope), _collecting_sink(notes), calling():
                try:
                    with guard.admit(verb, bound.arguments, _roots):
                        payload = build(
                            *args, **kwargs, **{name: values[name] for name in supplied}
                        )
                except Refusal as exc:
                    exc.envelope, exc.notes = env, tuple(notes)
                    raise
            if "envelope" not in supplied:
                payload = envelope.enveloped(env, payload)
            return noted(payload, notes)

        built.__signature__ = public  # type: ignore[attr-defined]
        REGISTRY.setdefault(verb, []).append(built)
        return built

    return decorate


def printed(payload: Mapping[str, Any], hidden: tuple[str, ...]) -> Any:
    """What `--json` prints: `payload` without the keys a verb has not yet
    printed; a route returns the same, so it equals the CLI's stdout."""
    if not hidden:
        return payload
    return {key: value for key, value in payload.items() if key not in hidden}
