"""What Vale is handed for a `.tex` draft: LaTeX markup blanked to spaces of the same width, so
every finding's line and column are the draft's own.

Vale reads `.tex` as Markdown, where LaTeX quotes become a code span and hide findings. Quotes
become straight ones: Vale loses findings on multi-byte curly quotes.
"""

import re
from collections.abc import Callable

VERBATIM = re.compile(
    r"(?s)\\begin\{(verbatim|lstlisting|minted|Verbatim|lstinputlisting)\}.*?\\end\{\1\}"
)
CITATION = re.compile(r"\\cite[a-zA-Z]*\s*(\[[^\]]*\])*\{[^}]*\}")
# Applied to the whole draft, so it must neither open on an escaped `\$` nor cross a blank line:
# either would turn the math after it into prose.
MATH = re.compile(r"(?<!\\)\$(?:(?!\n[ \t]*\n)[^$])*\$")
COMMAND = re.compile(r"\\(?:(?:begin|end)\{[^}]*\}|[A-Za-z]+\*?)")


def _blank_in(text: str) -> Callable[[re.Match], str]:
    """A match that opens its line keeps its first column as `.`: four leading spaces would be a
    Markdown code block, hiding the line from Vale.
    """

    def blank(match: re.Match) -> str:
        spaces = re.sub(r"[^\n]", " ", match.group(0))
        line_start = text.rfind("\n", 0, match.start()) + 1
        if text[line_start : match.start()].strip() or spaces.startswith("\n"):
            return spaces
        return "." + spaces[1:]

    return blank


def for_vale(text: str) -> str:
    text = text.replace("``", '""')
    for pattern in (VERBATIM, CITATION, MATH, COMMAND):
        text = pattern.sub(_blank_in(text), text)
    return text
