"""Where the project and the package are. Imports no configuration, so `webapp --setup` and
`config` can run when `config.toml` is missing or wrong.
"""

import os
from pathlib import Path

import chitragupta

# The same directory in a git checkout, different once installed: PACKAGE_ROOT follows the code,
# PROJECT_ROOT the user's corpus, drafts and config.
PACKAGE_ROOT = Path(chitragupta.__file__).resolve().parent

PROJECT_MARKER = "config.toml"
# What makes a folder a project to `config` and setup: the file they edit, or its example.
SETUP_MARKERS = (PROJECT_MARKER, f"{PROJECT_MARKER}.example")


def shipped(*parts: str) -> Path:
    """Resolved from the package, not the working directory."""
    return PACKAGE_ROOT.parent.joinpath(*parts)


def discover_project_root(
    cwd: "Path | None" = None, environ: "dict | None" = None
) -> "Path | None":
    """The project directory, or None. First hit wins: `CHITRAGUPTA_PROJECT` (relative to `cwd`),
    the nearest ancestor of `cwd` with a `config.toml`, then the directory above the package when it
    holds one (a git checkout).
    Not `CONFIG_PATH`: naming a config file must not move the whole data root.
    """
    environ = os.environ if environ is None else environ
    explicit = environ.get("CHITRAGUPTA_PROJECT")
    if explicit:
        # Resolved, or every derived path depends on a later cwd.
        return ((Path.cwd() if cwd is None else Path(cwd)) / explicit).resolve()
    start = (Path.cwd() if cwd is None else Path(cwd)).resolve()
    for candidate in (start, *start.parents):
        if (candidate / PROJECT_MARKER).is_file():
            return candidate
    beside_package = PACKAGE_ROOT.parent
    if (beside_package / PROJECT_MARKER).is_file():
        return beside_package
    return None


def discover_setup_root() -> "Path | None":
    """The project `config` and setup write to. A folder above you wins over the checkout beside
    the package, so a command run in one project never rewrites another's file.
    """
    explicit = os.environ.get("CHITRAGUPTA_PROJECT")
    if explicit:
        named = (Path.cwd() / explicit).resolve()
        return named if any((named / name).is_file() for name in SETUP_MARKERS) else None
    start = Path.cwd().resolve()
    for folder in (start, *start.parents):
        if any((folder / name).is_file() for name in SETUP_MARKERS):
            return folder
    beside = PACKAGE_ROOT.parent
    return beside if (beside / PROJECT_MARKER).is_file() else None
