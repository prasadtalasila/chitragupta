"""One sentence splitter, shared by every caller, so they agree on where a sentence ends.
Deliberately not a tokenizer: callers tolerate a seam landing a clause early or late.
"""

import re

# Split after . ! ? only before whitespace and a capital or opening bracket, and not after a known
# abbreviation or a single initial. Each lookbehind includes the period: it is evaluated after the
# terminator.
SENTENCE_SPLIT = re.compile(
    r"(?<!\b[A-Z]\.)(?<!\bFig\.)(?<!\bSect\.)(?<!\bEq\.)(?<!\bRef\.)"
    r"(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bcf\.)"
    r"(?<!\bal\.)(?<!\bvs\.)(?<!\bDr\.)(?<!\bNo\.)(?<!\bProf\.)(?<!\bpp\.)"
    r"(?<=[.!?])\s+(?=[A-Z\[(])"
)


def split(text: str) -> list[str]:
    """Stripped before splitting, so a leading newline cannot make the first sentence empty."""
    return SENTENCE_SPLIT.split(text.strip())


def spans(text: str) -> list[tuple[int, int]]:
    """Offsets into `text` itself, not a stripped copy. The contract: `[text[a:b] for a, b in
    spans(text)] == split(text)`.
    """
    found = []
    pos = 0
    for m in SENTENCE_SPLIT.finditer(text):
        found.append((pos, m.start()))
        pos = m.end()
    found.append((pos, len(text)))
    tightened = (_tighten(text, start, end) for start, end in found)
    return [(start, end) for start, end in tightened if end > start]


def _tighten(text: str, start: int, end: int) -> tuple[int, int]:
    lead = len(text[start:end]) - len(text[start:end].lstrip())
    body = text[start:end].strip()
    return (start + lead, start + lead + len(body))
