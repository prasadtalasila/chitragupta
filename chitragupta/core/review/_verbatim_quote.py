"""Quote it's edit for a copied passage, or None when in doubt: the marks
claim the words are the source's, so every word between them must be one
the scan matched, and the edit must not break the draft's markup."""

import re
import unicodedata
from collections import Counter
from typing import TYPE_CHECKING, TypedDict

from chitragupta.core import overlap_index
from chitragupta.core.review import _blocks

if TYPE_CHECKING:
    from chitragupta.core.review.verbatim_check._lexical import Scanned


class QuoteEdit(TypedDict):
    match: str
    text: str


# A double quotation mark of either markup, a citation, a LaTeX command, or
# a table's cell border.
_REFUSED = re.compile(r"[\"“”„«»]|``|''|\[@|\\[A-Za-z]|\||(?<!\\)&")
_MARKERS = re.compile(r"\*+|_+|`+|(?<!\\)\$+")
_PAIRS = {"}": "{", "]": "[", ")": "("}
# The run starts or ends inside a longer word, a number or a command.
_JOINED_BEFORE = re.compile(r"(?:\w|\w['’-]|\d[.,]|\\)$")
_JOINED_AFTER = re.compile(r"\w|['’-]\w|[.,]\d")

_EN, _EM = "\N{EN DASH}", "\N{EM DASH}"
_SPELLINGS = str.maketrans({"\N{RIGHT SINGLE QUOTATION MARK}": "'", "\N{HYPHEN}": "-"})
_LONG_DASH = re.compile(r"(?<!-)-{2,3}(?!-)")
_ESCAPED = re.compile(r"\\([%&#_])")
_IGNORED = frozenset(".,;:!?()[]{}'\"‘‚‛“”„‟«»‹›" + _EN + _EM)
_PIECE = re.compile(r"[^\W_]+|[^\w\s]|_")
_IN_WORD = re.compile(r"[^\W_]['\"‘‚‛“”„‟«»‹›][^\W_]")
# White space between two digits, marks beside it or not: "5 .5" is not "5.5".
_BETWEEN_DIGITS = re.compile(r"(?<=\d)\W+(?=\d)")
_SPACE = "\N{OPEN BOX}"
_SKIPPED = re.escape("".join(sorted(_IGNORED)))
# Up to two characters outside the run and its own first or last one: a
# symbol that counts, an apostrophe inside a word, or a mark inside a number.
_CUT_BEFORE = re.compile(rf"[^\s{_SKIPPED}].$|[^\W_]'\w$|\d[{_SKIPPED}]\d$", re.DOTALL)
_CUT_AFTER = re.compile(rf".[^\s{_SKIPPED}]|\w'[^\W_]|\d[{_SKIPPED}]\d", re.DOTALL)


def _balanced(match: str) -> bool:
    if any(count % 2 for count in Counter(_MARKERS.findall(match)).values()):
        return False
    opened = []
    for char in match:
        if char in _PAIRS.values():
            opened.append(char)
        elif char in _PAIRS and (not opened or opened.pop() != _PAIRS[char]):
            return False
    return not opened


def _all_matched(match: str, fragment: str) -> bool:
    """Whether the scan compared everything the passage says: code and
    citekeys are blanked before it, and it reads ASCII words only."""
    if any(ord(c) > 127 and unicodedata.category(c)[0] in "LMNS" for c in match):
        return False
    return overlap_index.WORD.findall(match.lower()) == fragment.split()


def _stands_alone(text: str, start: int, end: int) -> bool:
    """Whether the passage is whole words inside one block of the draft."""
    if _JOINED_BEFORE.search(text[max(0, start - 2) : start]):
        return False
    if _JOINED_AFTER.match(text[end : end + 2]):
        return False
    lines = text[text.rfind("\n", 0, start) + 1 : end].split("\n")
    return len(_blocks.spans(lines)) == 1


def _plain(text: str) -> str:
    """One spelling of what the two sides may write differently."""
    text = unicodedata.normalize("NFKC", text).casefold().translate(_SPELLINGS)
    text = _BETWEEN_DIGITS.sub(lambda gap: re.sub(r"\s+", _SPACE, gap[0]), text)
    return _LONG_DASH.sub(lambda dash: _EN if len(dash[0]) == 2 else _EM, text)


def _in_number(char: str) -> bool:
    return char.isdigit() or char == _SPACE


def _pieces(text: str) -> list[tuple[str, int, int]]:
    """`(piece, start, end)` for each word and symbol of `text` that must
    match, every one but white space, which `_plain` has marked where it
    counts, and the `_IGNORED` marks, which count too inside a word and
    between two digits."""
    kept: list[tuple[str, int, int]] = []
    passed: list[tuple[str, int, int]] = []
    for found in _PIECE.finditer(text):
        piece = (found[0], found.start(), found.end())
        if found[0] in _IGNORED and not _IN_WORD.match(text, max(0, found.start() - 1)):
            passed.append(piece)
            continue
        if kept and _in_number(kept[-1][0][-1]) and _in_number(found[0][0]):
            kept += passed
        kept.append(piece)
        passed = []
    return kept


def _reads_the_same(match: str, source: str, latex: bool) -> bool:
    """Whether the source has these words and symbols in this order and no
    other among them, and they are not cut out of a longer term there: the
    scan compares ASCII words only, so it sees no symbol."""
    if latex:
        # An unescaped `%` starts a comment.
        if re.search(r"(?<!\\)%", match):
            return False
        match = match.replace("~", " ")
    wanted = [piece for piece, _, _ in _pieces(_plain(_ESCAPED.sub(r"\1", match)))]
    text = _plain(source)
    pieces = _pieces(text)
    for first in range(len(pieces) - len(wanted) + 1):
        run = pieces[first : first + len(wanted)]
        if [piece for piece, _, _ in run] == wanted:
            start, end = run[0][1], run[-1][2]
            before, after = text[max(0, start - 2) : start + 1], text[end - 1 : end + 2]
            if not _CUT_BEFORE.search(before) and not _CUT_AFTER.match(after):
                return True
    return False


def quote_edit(
    finding: dict, scanned: "Scanned", source: str | None, *, latex: bool
) -> QuoteEdit | None:
    """`source` is the text of the paper's passage holding the run, or None
    when no passage can be read."""
    if finding["tier"] != "exact" or finding["matched_words"] != finding["span_words"]:
        return None
    if finding["quoted"] or finding["paragraph"] != finding["end_paragraph"]:
        return None
    # The paper the card shows, not another paper with the same words.
    if finding["citekey"] not in scanned.paragraph_citekeys[finding["paragraph"] - 1]:
        return None
    match = finding["draft_text"]
    if _REFUSED.search(match) or not _balanced(match):
        return None
    if not _all_matched(match, finding["fragment"]):
        return None
    if source is None or not _reads_the_same(match, source, latex):
        return None
    if not _stands_alone(scanned.text, finding["char_start"], finding["char_end"]):
        return None
    return QuoteEdit(match=match, text=f"``{match}''" if latex else f'"{match}"')
