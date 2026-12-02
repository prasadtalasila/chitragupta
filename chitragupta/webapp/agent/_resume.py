"""The command line that resumes a conversation in a terminal: a Codex
thread, or an OpenCode session, resumes only from the webapp's own home.
Pure."""

import os
import re
import shlex
from pathlib import PurePath

WINDOWS = os.name == "nt"
_BARE = re.compile(r"[A-Za-z0-9._-]+")


def quote(word: str, *, windows: bool = WINDOWS) -> str:
    if not windows:
        return shlex.quote(word)
    return word if _BARE.fullmatch(word) else "'" + word.replace("'", "''") + "'"


def claude(session_id: str | None, *, windows: bool = WINDOWS) -> str | None:
    return None if session_id is None else f"claude --resume {quote(session_id, windows=windows)}"


def _with(variable: str, path: PurePath, command: str, *, windows: bool) -> str:
    if windows:
        kept = str(path).replace("'", "''")
        return f"$env:{variable}='{kept}'; {command}"
    return f"{variable}={quote(str(path), windows=False)} {command}"


def codex(home: PurePath, session_id: str | None, *, windows: bool = WINDOWS) -> str | None:
    if session_id is None:
        return None
    resume = f"codex resume {quote(session_id, windows=windows)}"
    return _with("CODEX_HOME", home, resume, windows=windows)


# The session is in the webapp's database; the terminal keeps the person's config.
def opencode(data: PurePath, session_id: str | None, *, windows: bool = WINDOWS) -> str | None:
    if session_id is None:
        return None
    resume = f"opencode --session {quote(session_id, windows=windows)}"
    return _with("XDG_DATA_HOME", data, resume, windows=windows)
