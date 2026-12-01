"""A builder's result as its caller gets it, the CLI and the webapp alike:
the payload with the envelope and the notes (#1275). Standard library only."""

import functools
import inspect
from collections.abc import Callable, Mapping
from typing import Any, TypedDict

from chitragupta.core import envelope, events
from chitragupta.core.invocation import Invocation

NOTES = "notes"

# Passed to a builder that declares them, never typed arguments: `envelope`
# to one that places the fields itself, `notes` to one that files a copy.
SUPPLIED = ("envelope", "notes")


class Noted(TypedDict):
    notes: list[str]


REGISTRY: dict[str, list[Callable[..., Any]]] = {}

# One per verb, shared by its builders, so the parser check (#1275 F4) has
# one declaration to compare each leaf with.
INVOCATIONS: dict[str, Invocation] = {}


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


def command(invocation: Invocation) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Registers a builder under `invocation`'s verb and returns it wrapped:
    its payload gains the envelope (placed by the builder when it takes
    `envelope`), `command` built by `invocation` from the bound arguments,
    and ends with `notes`, each note the caller's sink also receives."""
    verb = invocation.verb
    if INVOCATIONS.setdefault(verb, invocation) is not invocation:
        raise ValueError(f"{verb!r} already has another invocation.")

    def decorate(build: Callable[..., Any]) -> Callable[..., Any]:
        signature = inspect.signature(build)
        supplied = [name for name in SUPPLIED if name in signature.parameters]
        public = signature.replace(
            parameters=[p for name, p in signature.parameters.items() if name not in SUPPLIED]
        )

        @functools.wraps(build)
        def built(*args: Any, **kwargs: Any) -> dict:
            bound = public.bind(*args, **kwargs)
            bound.apply_defaults()
            env = envelope.envelope(verb, invocation.command(bound.arguments))
            notes: list[str] = []
            values = {"envelope": env, "notes": notes}
            with events.sink(_collect(notes, events.current())):
                payload = build(*args, **kwargs, **{name: values[name] for name in supplied})
            if "envelope" not in supplied:
                payload = envelope.enveloped(env, payload)
            return noted(payload, notes)

        built.__signature__ = public  # type: ignore[attr-defined]
        REGISTRY.setdefault(verb, []).append(built)
        return built

    return decorate
