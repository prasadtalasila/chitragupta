"""Standard library only: `chitragupta --help` imports it."""

import functools
import tomllib
from pathlib import Path

DISTRIBUTION = "chitragupta-cli"

# The checkout root, where `config.shipped()` resolves it; a wheel ships none.
PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


def distribution_version() -> str | None:
    """What pip installed, or None. Not always the code that runs, which is `version`."""
    try:
        from importlib.metadata import version as installed

        return installed(DISTRIBUTION)
    except ImportError:  # PackageNotFoundError is one; naming it fails when its import was cut off
        return None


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
    """The running code's version; "unknown" rather than raising."""
    return _checkout_version() or distribution_version() or "unknown"
