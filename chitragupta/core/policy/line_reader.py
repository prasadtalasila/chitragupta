"""How the rules that refuse read a line: every spelling of it, every program it could run, and its
words. A rule that allows never reads this way: it asks `lines.plain`, `lines.read_line` or
`sequence.split`, which answer None for a line they cannot read, and None is never allowed.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property, lru_cache

from chitragupta.core.policy import lines

# Each cut is for the rules named at it: made alike, some line a rule refuses today would pass.

# For the terminal rule. A word keeps its backtick, which that rule cannot expand and so refuses,
# and its `=`, which it splits itself.
WHOLE_WORDS = re.compile(r"[\s;&|()<>]+")
# For the globs and the Codex home. A word keeps its `=`, as the shell reads `x=*`: no glob.
SHELL_WORDS = re.compile(r"[\s;&|()<>`]+")
# For the rules that refuse a private name wherever it stands: quoted, or after a `=`.
PATH_WORDS = re.compile(r"[\s;&|()<>`'\"=]+")
# The same, cut at each part of a path and at a variable.
PATH_SEGMENTS = re.compile(r"[\s/\\'\"=;&|()<>`:$]+")

# What makes a word a glob for the rules that look on disk or for a name. The terminal rules hold
# sets of their own: `terminal.py` all that could spell `chitragupta`, and `terminal_paths.py` a `]`
# too, with a brace as a word it cannot expand.
OPENS_GLOB = frozenset("*?[{")

# Where the terminal rule ends a command. Not at a `(`, `$(` or backtick, as `lines.SEPARATOR` does:
# a word holding one stays whole there, and is refused as a word that rule cannot expand.
_COMMAND_END = re.compile(r"\|\||&&|[;&|\r\n]")

# What PowerShell reads as a quote beside `'` and `"`, any mark of a kind closing any other. Every
# other shell reads a letter.
_STRAIGHT = str.maketrans(
    {**dict.fromkeys("\u2018\u2019\u201a\u201b", "'"), **dict.fromkeys("\u201c\u201d\u201e", '"')}
)


def straightened(text: str) -> str | None:
    """As PowerShell reads its curly quotes; None when it holds none."""
    straight = text.translate(_STRAIGHT)
    return None if straight == text else straight


def joined(text: str) -> str:
    """As the shell reads a line that a backslash continues."""
    return text.replace("\\\r\n", "").replace("\\\n", "")


def commands(text: str) -> list[str]:
    """As the agent wrote each, quotes included."""
    return _COMMAND_END.split(joined(text))


# A function of the text alone, whatever harness or tool sent it. Kept for the next decision too, so
# nothing it hands out may be changed.
@dataclass(frozen=True)
class Line:
    text: str

    @cached_property
    def spellings(self) -> tuple[str, ...]:
        """The line, and as the shell would read its quotes and escapes."""
        return tuple(text for text in lines.spellings(self.text))

    @cached_property
    def programs(self) -> tuple[tuple[str, tuple[str, ...]], ...]:
        """Seen through `sh -c` and `env`."""
        return tuple((name, tuple(args)) for name, args in lines.programs(self.text))

    def words(self, cut: re.Pattern[str]) -> Iterator[str]:
        """In every spelling, so one may come twice."""
        return (word for text in self.spellings for word in cut.split(text) if word)


@lru_cache(maxsize=32)
def read(text: str) -> Line:
    return Line(text)
