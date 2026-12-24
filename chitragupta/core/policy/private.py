"""The one list of directories the agent may not reach, which every path rule
in `core/policy/` reads, so a new private directory reaches every rule."""

from pathlib import Path


def named(layout) -> list[Path]:
    """Each named uniquely enough that a line naming its last part is refused."""
    homes = (layout.codex_home, layout.opencode_home)
    return [layout.scope_dir, layout.runtime_dir, *(home for home in homes if home is not None)]


def person(layout) -> list[Path]:
    """Denied whole, whichever project's."""
    return [*layout.codex_dirs, *layout.opencode_dirs, layout.runtime_dir.parent]


def secret_parts(parts) -> bool:
    """`parts` must be folded."""
    return any(p == ".git" or p.startswith(".env") for p in parts)


def secret_part(path: Path) -> bool:
    """Folded."""
    return secret_parts(Path(str(path).casefold()).parts)


def owned(layout) -> list[Path]:
    return [*named(layout), *person(layout)]
