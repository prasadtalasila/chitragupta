"""What `decide` keeps from the agent of the webapp's per-user runtime
folders, whichever project's, beyond the resolved paths it compares: the
variables that name the state directory, in any spelling, and a path that
is, or could glob to, `state/chitragupta` or `AppData/Local/chitragupta`
(`core/webapp_runtime.py`'s rule). Another application's folder beside
it, such as `~/.local/state/<other>`, stays a read like any other."""

import fnmatch
import re

from chitragupta.core.policy import lines

VARIABLES = ("XDG_STATE_HOME", "LOCALAPPDATA")
FOLDER = "chitragupta"
PARENTS = (("state",), ("appdata", "local"))

_WORDS = re.compile(r"[\s;&|()<>`'\"=]+")
_SEGMENTS = re.compile(r"[/\\:$%]+")
_BRACES = re.compile(r"\{[^}]*\}")


def names_variable(line: str) -> bool:
    """Whether the line names a state variable in any spelling, assignments,
    `$env:` and `%...%` included."""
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
    """Whether a path in `text` is, or could glob to, a runtime folder's
    parent: `state/chitragupta` or `AppData/Local/chitragupta`, case-folded."""
    words = (word for spelled in lines.spellings(text) for word in _WORDS.split(spelled))
    return any(_reaches([p for p in _SEGMENTS.split(word.casefold()) if p]) for word in words)


def named(text: str) -> bool:
    return names_variable(text) or names_folder(text)
