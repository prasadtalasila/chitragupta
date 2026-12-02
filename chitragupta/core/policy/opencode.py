"""What `decide` keeps from the agent for OpenCode: the server's password,
which answers the server's permission requests, and the project's root
config files, which the next `opencode serve` loads."""

from pathlib import Path

from chitragupta.core.policy import lines

PASSWORD = "OPENCODE_SERVER_PASSWORD"
ROOT_CONFIGS = ("opencode.json", "opencode.jsonc")


def names_password(line: str) -> bool:
    """Whether the line names the password in any spelling or case."""
    return any(PASSWORD.casefold() in text.casefold() for text in lines.spellings(line))


# Resolved, so a write through a link to it, or to the file it links to,
# is the same write; folded, for a case-insensitive file system.
def root_config(path: Path, root: Path) -> bool:
    """Whether a resolved path is one of the root's config files."""
    folded = str(path).casefold()
    return any(folded == str((root / name).resolve()).casefold() for name in ROOT_CONFIGS)
