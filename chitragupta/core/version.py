"""Standard library only: `chitragupta --help` imports it."""


def installed_version() -> str:
    """Returns "unknown" rather than raising."""
    try:
        from importlib.metadata import version

        return version("chitragupta-cli")
    except ImportError:  # PackageNotFoundError is one; naming it fails when its import was cut off
        return "unknown"
