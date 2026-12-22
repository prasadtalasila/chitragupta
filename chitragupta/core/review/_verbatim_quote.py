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


def quote_edit(finding: dict, scanned: "Scanned", *, latex: bool) -> QuoteEdit | None:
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
    if not _stands_alone(scanned.text, finding["char_start"], finding["char_end"]):
        return None
    return QuoteEdit(match=match, text=f"``{match}''" if latex else f'"{match}"')
