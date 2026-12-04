"""The draft's own quotations: which spans `review quotation` checks
beside the dossier's `quote:` lines, and how several cited keys combine.

A quotation is a double-quoted or LaTeX ``` ``...'' ``` span of `WORDS` or
more words in a sentence that cites, or a block quotation whose paragraph
or introducing sentence cites. Fewer words is a scare quote or a quoted
term, and an inline quotation ending in "?" is the author's own question;
neither is checked. Code, comments and link targets are blanked first
(`citation_gate._blank_code`), so a string literal is not a quotation.
"""

import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterator

from chitragupta.core import quote_spans
from chitragupta.core.draft import citation_gate, references
from chitragupta.core.draft.dossier._evidence_check import normalise_quote
from chitragupta.core.draft.style_quotes import LATEX_QUOTED
from chitragupta.core.review._quotation_match import Checked

WORDS = 4

# Terminal punctuation (and any closing marks after it) before whitespace,
# or a blank line: where a sentence ends.
_SENTENCE_END = re.compile(r"[.!?][\"”')\]]*(?=\s)|\n[ \t]*\n")
_TERMINAL = re.compile(r"[.!?][\"”')\]]*\s*$")
_QUESTION = re.compile(r"\?[\"”’')\]]*\s*$")
_CITATION = re.compile(
    r"\[[^\]\n]*@[^\]\n]*\]|\\[A-Za-z]*[Cc]ite[A-Za-z]*\*?(?:\s*\[[^\]]*\])*\s*\{[^}]*\}"
)
_TRAILING_CITATION = re.compile(rf"[ \t]*(?:{_CITATION.pattern})?")
_TEX_COMMAND = re.compile(r"\\[A-Za-z]+\*?")
_MARKDOWN_BLOCK = re.compile(r"(?m)(?:^[ \t]{0,3}>[^\n]*(?:\n|\Z))+")
_LATEX_BLOCK = re.compile(r"\\begin\{(quote|quotation)\}(.*?)\\end\{\1\}", re.S)
_MARKS = re.compile(r"[\"“”‘’`']")


def normalised(quote: str) -> str:
    """`quote` with quote marks dropped and whitespace collapsed: the
    equality under which a prose quotation is a dossier `quote:`."""
    return " ".join(_MARKS.sub("", quote).split())


def _cleaned(quote: str, latex: bool) -> str:
    quote = _CITATION.sub(" ", quote)
    if latex:
        quote = _TEX_COMMAND.sub(" ", quote)
    return normalise_quote(" ".join(quote.split()))


def _last(ends: list[int], at: int, *, inclusive: bool = True) -> int:
    """The last sentence end at or before `at` (before, if not inclusive)."""
    index = (bisect_right if inclusive else bisect_left)(ends, at)
    return ends[index - 1] if index else 0


def _sentence_stop(text: str, at: int, quote: str) -> int:
    """Where the sentence around a span closing at `at` stops. A quotation
    that ends its own sentence owns only the citation straight after it,
    never the next sentence's."""
    if _TERMINAL.search(quote):
        return _TRAILING_CITATION.match(text, at).end()
    found = _SENTENCE_END.search(text, at)
    return found.end() if found else len(text)


def _inline(
    text: str, prose: str, latex: bool, ends: list[int], blocks: list[tuple[int, int]]
) -> Iterator[tuple[int, str, list[str]]]:
    """(offset, inner text, keys) for each inline quotation outside a block."""
    spans = [(start, end, 1) for start, end in quote_spans.double_quoted(prose)]
    if latex:
        spans += [(m.start(), m.end(), 2) for m in LATEX_QUOTED.finditer(prose)]
    for start, end, mark in spans:
        if any(low <= start < high for low, high in blocks):
            continue
        quote = prose[start + mark : end - mark]
        if _QUESTION.search(quote):
            continue
        begin, stop = _last(ends, start), _sentence_stop(prose, end, quote)
        yield start, quote, references.used_citekeys(text[begin:stop], latex=latex)


def _blocks(
    text: str, prose: str, latex: bool, ends: list[int]
) -> Iterator[tuple[int, int, str, list[str]]]:
    """(offset, end, inner text, keys) for each block quotation."""
    if latex:
        found = [(m.start(), m.end(), m.group(2)) for m in _LATEX_BLOCK.finditer(prose)]
    else:
        found = [
            (m.start(), m.end(), re.sub(r"(?m)^[ \t]{0,3}>[ \t]?", "", m.group(0)))
            for m in _MARKDOWN_BLOCK.finditer(prose)
        ]
    for start, end, inner in found:
        # Strictly before: the end of the introducing sentence itself must
        # not start the context, or its citation is lost.
        intro = len(prose[:start].rstrip())
        context = text[_last(ends, intro, inclusive=False) : end]
        yield start, end, inner, references.used_citekeys(context, latex=latex)


def prose_quotes(text: str, latex: bool) -> list[tuple[str, tuple[str, ...]]]:
    """(quotation, its cited keys) for each quotation the draft writes in
    a citing sentence, in document order. A quotation written twice is one
    entry with every key either sentence cites, so one error is one
    finding id."""
    prose = citation_gate._blank_code(text, latex=latex, prose_only=True)
    ends = [m.end() for m in _SENTENCE_END.finditer(prose)]
    blocks = list(_blocks(text, prose, latex, ends))
    regions = [(start, end) for start, end, _, _ in blocks]
    candidates = [(start, inner, keys) for start, _, inner, keys in blocks]
    candidates += _inline(text, prose, latex, ends, regions)
    found: dict[str, dict[str, None]] = {}
    for _, raw, keys in sorted(candidates, key=lambda c: c[0]):
        quote = _cleaned(raw, latex)
        if keys and len(quote.split()) >= WORDS:
            found.setdefault(quote, {}).update(dict.fromkeys(keys))
    return [(quote, tuple(keys)) for quote, keys in found.items()]


def combine(checks: list[Checked]) -> Checked:
    """One verdict over every key a quotation cites: `found` if any key
    has it, else `absent` if any checkable key lacks it, else
    `unverifiable`. The deciding key's `Checked` is returned."""
    for verdict in ("found", "absent"):
        for one in checks:
            if one.verdict == verdict:
                return one
    return checks[0]
