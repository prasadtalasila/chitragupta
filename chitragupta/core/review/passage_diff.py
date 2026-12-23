"""Word-level markup for the two sides of a finding. Compared on normalised tokens, marked up on the
real ones: the draft side is already normalised and the source is raw. In the shared layer, because
`review/agenda/` must not import an aid.
"""

import re
from difflib import SequenceMatcher
from typing import Literal, TypedDict

# Case-preserving; `overlap_index.WORD` splits on capitals.
_WORD = re.compile(r"[A-Za-z0-9]+")

# `**` for a word this side has and the other does not; `*` for one the draft dropped. Not `~~`:
# pandoc compiles it to `\st{}`, needing `soul.sty`, which a TeX install may lack, and the PDF is
# then skipped.
_CHANGED = "**"
_DROPPED = "*"

Mark = Literal["none", "changed", "dropped"]

_DELIMITERS: dict[Mark, str] = {"none": "", "changed": _CHANGED, "dropped": _DROPPED}


class Marked(TypedDict):
    text: str
    mark: Mark


def _tokens(text: str) -> list[tuple[int, int, str]]:
    """One tokenization, so the diff and the markup cannot disagree about which word is which."""
    return [(m.start(), m.end(), m.group().lower()) for m in _WORD.finditer(text)]


def _split(
    text: str, tokens: list[tuple[int, int, str]], runs: list[tuple[int, int, Mark]]
) -> list[Marked]:
    """Both ends of a run are inclusive, so a substituted phrase is one piece and punctuation around
    it stays outside. The pieces rejoin to `text` exactly.
    """
    pieces: list[Marked] = []
    at = 0
    for first, last, mark in runs:
        start, end = tokens[first][0], tokens[last][1]
        pieces += [
            Marked(text=text[at:start], mark="none"),
            Marked(text=text[start:end], mark=mark),
        ]
        at = end
    pieces.append(Marked(text=text[at:], mark="none"))
    return [piece for piece in pieces if piece["text"]]


def one_line(text: str) -> str:
    """A newline would end the one-line Markdown blockquote both callers render into. Render-time
    only: the stored `source_text` keeps its real whitespace.
    """
    return " ".join(text.split())


def marked(draft_text: str, source_text: str) -> tuple[list[Marked], list[Marked]]:
    """Adjacent opcodes of one kind are joined into one run. One-sided words are marked on their
    side, differing words on both.
    """
    draft_tokens, source_tokens = _tokens(draft_text), _tokens(source_text)
    matcher = SequenceMatcher(
        # `autojunk` off: on long sequences it treats every stopword as junk, hiding exactly the
        # substitutions this shows.
        None,
        [t[2] for t in draft_tokens],
        [t[2] for t in source_tokens],
        autojunk=False,
    )
    draft_runs: list[tuple[int, int, Mark]] = []
    source_runs: list[tuple[int, int, Mark]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        # difflib's tags turn `a` (draft) into `b` (source), the reverse of a reader's view: delete
        # is the draft adding words, insert is the draft dropping them. `x2 - 1` because `_split`
        # wants the last token.
        if tag in ("replace", "delete"):
            draft_runs.append((i1, i2 - 1, "changed"))
        if tag == "replace":
            source_runs.append((j1, j2 - 1, "changed"))
        elif tag == "insert":
            source_runs.append((j1, j2 - 1, "dropped"))
    return (
        _split(draft_text, draft_tokens, draft_runs),
        _split(source_text, source_tokens, source_runs),
    )


def _rendered(pieces: list[Marked]) -> str:
    return "".join(f"{(d := _DELIMITERS[p['mark']])}{p['text']}{d}" for p in pieces)


def annotate(draft_text: str, source_text: str) -> tuple[str, str]:
    draft, source = marked(draft_text, source_text)
    return _rendered(draft), _rendered(source)
