"""A draft's prose words with their offsets, and the heading each sits under.

Citekeys, mathematics, code, comments and LaTeX commands are not words:
retention measures prose a person reads. Offsets are the source's, so a
tint lands on the characters the reader sees.
"""

import re
from dataclasses import dataclass

from chitragupta.core._code_regions import blank_latex_verbatim
from chitragupta.core.draft._markdown_inert import blank

BEFORE_FIRST_HEADING = "(before the first heading)"

_MD_NOT_PROSE = re.compile(
    r"https?://\S+|\$\$.*?\$\$|\$[^$\n]+\$|\[[^\]\n]*@[^\]\n]*\]|(?<![\w@])@[\w:.-]+|<!--.*?-->",
    re.DOTALL,
)
_TEX_NOT_PROSE = re.compile(
    r"\\begin\{(equation|align|gather|multline|eqnarray|displaymath)(\*?)\}.*?\\end\{\1\2\}"
    r"|(?<!\\)%[^\n]*|\$\$.*?\$\$|\$[^$\n]+\$|\\\[.*?\\\]|\\\(.*?\\\)"
    r"|\\(?:cite\w*|ref|eqref|label|input|include|begin|end)\*?(?:\[[^\]]*\])*\{[^}]*\}"
    r"|\\[A-Za-z]+\*?",
    re.DOTALL,
)
_WORD = re.compile(r"[^\W_](?:[\w'’-]*[^\W_])?")
_MD_HEADING = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t#]*$", re.MULTILINE)
_TEX_HEADING = re.compile(r"\\(?:chapter|section|subsection|subsubsection)\*?\{([^}]*)\}")


@dataclass(frozen=True)
class Word:
    text: str
    start: int
    end: int


def _blanked(pattern: re.Pattern, text: str) -> str:
    return pattern.sub(lambda match: re.sub(r"[^\n]", " ", match.group()), text)


def prose_of(text: str, is_tex: bool) -> str:
    if is_tex:
        return _blanked(_TEX_NOT_PROSE, blank_latex_verbatim(text))
    return _blanked(_MD_NOT_PROSE, blank(text))


def words(text: str, is_tex: bool) -> list[Word]:
    return [
        Word(match.group(), match.start(), match.end())
        for match in _WORD.finditer(prose_of(text, is_tex))
    ]


def headings(text: str, is_tex: bool) -> list[tuple[int, str]]:
    # A Markdown heading is found in the prose, so a `#` line in a code block is none; its
    # title is read from the source, where its own code spans are not blanked.
    found = _TEX_HEADING.finditer(text) if is_tex else _MD_HEADING.finditer(blank(text))
    source = _TEX_HEADING if is_tex else _MD_HEADING
    return [
        (match.start(), " ".join(source.match(text, match.start()).group(1).split()))
        for match in found
    ]


def section_at(marks: list[tuple[int, str]], offset: int) -> str:
    found = BEFORE_FIRST_HEADING
    for start, title in marks:
        if start > offset:
            break
        found = title
    return found
