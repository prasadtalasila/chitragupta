"""What `decide` keeps from the agent of the webapp's per-user runtime folders
(`core/webapp_runtime.py`): the variables that name the state directory, and a path that is, or
could glob to, one. Another application's folder beside it stays an ordinary read.
"""

import fnmatch
import re

from chitragupta.core.policy import line_reader, lines

VARIABLES = ("XDG_STATE_HOME", "LOCALAPPDATA")
FOLDER = "chitragupta"
PARENTS = (("state",), ("appdata", "local"))

_SEGMENTS = re.compile(r"[/\\:$%]+")
_BRACES = re.compile(r"\{[^}]*\}")


def names_variable(line: str) -> bool:
    """Assignments, `$env:` and `%...%` included."""
    folded = [text.casefold() for text in lines.spellings(line)]
    return any(name.casefold() in text for name in VARIABLES for text in folded)


def _matches(segment: str, name: str) -> bool:
    return segment == name or fnmatch.fnmatchcase(name, _BRACES.sub("*", segment))


def _reaches(segments: list[str]) -> bool:
    for at, segment in enumerate(segments):
        if not _matches(segment, FOLDER):
            continue
        for parents in PARENTS:
            before = segments[max(0, at - len(parents)) : at]
            if len(before) == len(parents) and all(map(_matches, before, parents)):
                return True
    return False


def names_folder(text: str) -> bool:
    words = (
        word for spelled in lines.spellings(text) for word in line_reader.PATH_WORDS.split(spelled)
    )
    return any(_reaches([p for p in _SEGMENTS.split(word.casefold()) if p]) for word in words)


def named(text: str) -> bool:
    return names_variable(text) or names_folder(text)
