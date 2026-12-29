"""The three fields every `--json` document carries."""

from collections.abc import Mapping
from typing import TypedDict

from chitragupta.core.version import version


class Envelope(TypedDict):
    verb: str
    command: str
    version: str


def envelope(verb: str, command: str) -> Envelope:
    return Envelope(verb=verb, command=command, version=version())


def enveloped(env: Envelope, payload: Mapping[str, object]) -> dict:
    clash = [key for key in env if key in payload]
    if clash:
        raise ValueError(f"The payload already carries {clash}, which the envelope adds.")
    return {**env, **payload}
