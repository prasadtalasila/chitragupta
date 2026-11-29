"""Standard library only: `chitragupta --help` imports it."""


def installed_version() -> str:
    """The installed distribution's version, via `importlib.metadata`
    (an install has no `pyproject.toml`); "unknown" rather than raising.
    """
    try:
        from importlib.metadata import PackageNotFoundError, version

        return version("chitragupta-cli")
    except (ImportError, PackageNotFoundError):
        return "unknown"
