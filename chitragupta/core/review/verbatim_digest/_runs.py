"""A verbatim digest read as citation-terminated runs. A citation covers every sentence back to the
previous citation or the block start; trailing text is an uncited run. A bracket is a citation only
if the extractor finds a key (`[sic]` leaves a run open).

A run is `own` (checked for support, not copying) when closed by `[see @key]`, under an `<!-- own:
why -->` line, or a table row.
"""

import re
from dataclasses import dataclass

from chitragupta.core.draft import citation_gate
from chitragupta.core import sentences
from chitragupta.core.review import _blocks, _claims

# At least one `@`; whether it is a citation is the extractor's call.
_BRACKET = re.compile(r"\[[^\[\]]*@[^\[\]]*\]")

_SEE = re.compile(r"^\[\s*see\b", re.IGNORECASE)

_OWN = re.compile(r"^\s*<!--\s*own:.*-->\s*$")

# A block right after a displayed equation may open on "where".
_MATH_CLOSE = re.compile(r"^\s*(?:```|\$\$|\\\])\s*$")
_MATH_OPEN = re.compile(r"^\s*<!--\s*math\s*-->\s*$")

# `_claims` would blank an inline code span into a copy-mismatch (#1172), so backticks become
# spaces (same length, no offset moves). A span with `@` stays code: a citekey shown as code is not
# a citation.
_INLINE_CODE = re.compile(r"(?<!`)`([^`\n@]+)`(?!`)")

# A run naming a figure the digest shows points at something the reader can see.
_SHOWN = re.compile(r"\b(?:Figure|Fig\.)\s*(\d+(?:\.\d+)*)\s+of\s+\[@([^\s,;\]]+)")

# A page locator is a hint: the found page is reported.
_PAGES = re.compile(r"\b(?:pp?\.|pages?)\s*(\d+)(?:\s*[-–—]+\s*(\d+))?")

# Blanked first, so a key that begins with `page` is not read as a locator.
_CITEKEY_TOKEN = re.compile(r"@[^\s,;\]]+")

# A wordless sentence (the `.` after `[@key].`) belongs to the closed run.
_HAS_WORD = re.compile(r"\w")


@dataclass(frozen=True)
class Run:
    """`lines` has one line per sentence (#496), `line` is the first. `citekeys` is empty exactly
    for an uncited tail; `cited` is the page hint `(first, last)` or None.
    """

    line: int
    lines: tuple[int, ...]
    sentences: tuple[str, ...]
    citekeys: tuple[str, ...]
    cited: tuple[int, int] | None
    own: bool = False
    follows: tuple[str, ...] | None = None
    after_math: bool = False

    @property
    def text(self) -> str:
        return " ".join(self.sentences)

    @property
    def words(self) -> int:
        return len(self.text.split())


def cited_pages(citation: str) -> tuple[int, int] | None:
    match = _PAGES.search(_CITEKEY_TOKEN.sub(" ", citation))
    if match is None:
        return None
    first = int(match.group(1))
    last = int(match.group(2)) if match.group(2) else first
    return (min(first, last), max(first, last))


def _segments(block: str) -> list[tuple[int, str, str | None]]:
    """The trailing piece has citation None."""
    found, at = [], 0
    for match in _BRACKET.finditer(block):
        if not citation_gate.extract_citekeys_from_line(match.group(0)):
            continue
        found.append((at, block[at : match.start()], match.group(0)))
        at = match.end()
    found.append((at, block[at:], None))
    return found


def _before(lines: list[str], start: int) -> tuple[str, int]:
    index = start - 2
    while index >= 0 and not lines[index].strip():
        index -= 1
    return (lines[index], index) if index >= 0 else ("", -1)


def _after_math(lines: list[str], start: int) -> bool:
    line, index = _before(lines, start)
    if not _MATH_CLOSE.match(line):
        return False
    if line.strip() != "```":
        return True
    opener = index - 1
    while opener >= 0 and lines[opener].strip() != "```":
        opener -= 1
    return opener > 0 and bool(_MATH_OPEN.match(lines[opener - 1]))


def _own_block(lines: list[str], start: int, raw_block: list[str]) -> bool:
    above = lines[start - 2] if start >= 2 else ""
    return bool(_OWN.match(above) or _blocks.TABLE_ROW.match(raw_block[0]))


def shown_figures(text: str) -> frozenset[tuple[str, str]]:
    return frozenset((key, number) for number, key in _SHOWN.findall(text))


def runs(text: str) -> list[Run]:
    found = []
    lines = text.splitlines()
    readable = _INLINE_CODE.sub(lambda m: f" {m[1]} ", text)
    for start, raw_block, block in _claims.claim_blocks(readable):
        own_block = _own_block(lines, start, raw_block)
        after_math = _after_math(lines, start)
        # A citekey cell attributes the whole row, wherever the column sits.
        row_keys = (
            tuple(citation_gate.extract_citekeys_from_line(block))
            if _blocks.TABLE_ROW.match(raw_block[0])
            else ()
        )
        follows: tuple[str, ...] | None = None
        for offset, segment, citation in _segments(block):
            spans = [(a, b) for a, b in sentences.spans(segment) if _HAS_WORD.search(segment[a:b])]
            if not spans:
                continue
            at = tuple(_blocks.line_of_offset(start, raw_block, offset + a) for a, _ in spans)
            keys = (
                tuple(citation_gate.extract_citekeys_from_line(citation)) if citation else row_keys
            )
            found.append(
                Run(
                    at[0],
                    at,
                    tuple(segment[a:b] for a, b in spans),
                    keys,
                    cited_pages(citation) if citation else None,
                    own_block or bool(citation and _SEE.match(citation)),
                    follows,
                    after_math,
                )
            )
            follows = keys
    return found
