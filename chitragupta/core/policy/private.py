"""The one list of directories the agent may not reach, which every path rule
in `core/policy/` reads, so a new private directory reaches every rule."""

from pathlib import Path


def named(layout) -> list[Path]:
    """The webapp's own directories, each named uniquely enough that a line
    naming its last part is refused."""
    homes = (layout.codex_home, layout.opencode_home)
    return [layout.scope_dir, layout.runtime_dir, *(home for home in homes if home is not None)]


def person(layout) -> list[Path]:
    """The person's own directories, denied whole whichever project's: their
    Codex homes, their OpenCode data and config, and the folder holding every
    project's webapp runtime folder."""
    return [*layout.codex_dirs, *layout.opencode_dirs, layout.runtime_dir.parent]


def owned(layout) -> list[Path]:
    """Every private directory: the webapp's and the person's."""
    return [*named(layout), *person(layout)]
