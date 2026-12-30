"""What `decide` keeps from the agent for OpenCode: the server's password, which answers the
server's permission requests, the person's OpenCode directories, and the project's root config
files, which the next `opencode serve` loads.
"""

import fnmatch
import re
from pathlib import Path

from chitragupta.core.policy import lines

PASSWORD = "OPENCODE_SERVER_PASSWORD"
ROOT_CONFIGS = ("opencode.json", "opencode.jsonc")

_XDG_VARIABLES = ("xdg_data_home", "xdg_config_home")
_PATH_WORDS = re.compile(r"[\s;&|()<>`'\"=]+")
_GLOB = frozenset("*?[{")


def _opencode_segment(word: str) -> bool:
    parts = [part for part in re.split(r"[/\\]+", word) if part]
    if len(parts) < 2 and not re.search(r"[/\\]", word):
        return False
    for part in parts:
        if part == "opencode":
            return True
        if _GLOB & set(part) and any(map(str.isalpha, part)):
            if fnmatch.fnmatchcase("opencode", re.sub(r"\{[^}]*\}", "*", part)):
                return True
    return False


# Fails closed, as the `.codex` segment rule does: a path segment that is, or
# could glob to, `opencode`, or an XDG variable.
def names_person_dirs(line: str, layout) -> bool:
    if not layout.opencode_dirs:
        return False
    for text in lines.spellings(line):
        folded = text.casefold()
        if any(name in folded for name in _XDG_VARIABLES):
            return True
        if any(_opencode_segment(word) for word in _PATH_WORDS.split(folded)):
            return True
    return False


def names_password(line: str) -> bool:
    return any(PASSWORD.casefold() in text.casefold() for text in lines.spellings(line))


# Resolved, so a write through a link to it, or to the file it links to,
# is the same write; folded, for a case-insensitive file system.
def root_config(path: Path, root: Path) -> bool:
    folded = str(path).casefold()
    return any(folded == str((root / name).resolve()).casefold() for name in ROOT_CONFIGS)
