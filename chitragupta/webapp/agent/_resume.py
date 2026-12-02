"""The command line that resumes a conversation in a terminal: a Codex
thread resumes only from the webapp's own home. Pure."""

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


def codex(home: PurePath, session_id: str | None, *, windows: bool = WINDOWS) -> str | None:
    if session_id is None:
        return None
    resume = f"codex resume {quote(session_id, windows=windows)}"
    if windows:
        kept = str(home).replace("'", "''")
        return f"$env:CODEX_HOME='{kept}'; {resume}"
    return f"CODEX_HOME={quote(str(home), windows=False)} {resume}"
