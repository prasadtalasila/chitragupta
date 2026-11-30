"""The three fields every `--json` document carries (#1275). Standard library only."""

import functools
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

from chitragupta.core.version import installed_version

DISTRIBUTION = "chitragupta-cli"

# The checkout root, where `config.shipped()` resolves it; a wheel ships none.
PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


class Envelope(TypedDict):
    verb: str
    command: str
    version: str


def _checkout_version() -> str | None:
    try:
        with open(PYPROJECT, "rb") as handle:
            project = tomllib.load(handle)["project"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return None
    # Another wheel's stray pyproject.toml in site-packages names another project.
    if not isinstance(project, dict) or project.get("name") != DISTRIBUTION:
        return None
    return project.get("version")


@functools.cache
def version() -> str:
    return _checkout_version() or installed_version()


def envelope(verb: str, command: str) -> Envelope:
    return Envelope(verb=verb, command=command, version=version())


def enveloped(env: Envelope, payload: Mapping[str, object]) -> dict:
    """`env`'s keys first, then `payload`'s in its own order."""
    clash = [key for key in env if key in payload]
    if clash:
        raise ValueError(f"The payload already carries {clash}, which the envelope adds.")
    return {**env, **payload}
