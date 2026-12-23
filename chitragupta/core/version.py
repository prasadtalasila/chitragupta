"""Standard library only: `chitragupta --help` imports it."""


def installed_version() -> str:
    """Returns "unknown" rather than raising."""
    try:
        from importlib.metadata import PackageNotFoundError, version

        return version("chitragupta-cli")
    except (ImportError, PackageNotFoundError):
        return "unknown"
