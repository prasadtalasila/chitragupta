"""An agent's answer made into words that fit where the selected ones were: what wraps them and a
closing mark the sentence does not need are taken off, and an answer with more in it is told apart.
"""

import re

from chitragupta.core.review import _rewrite_cites
from chitragupta.core.review._feedback_checks import without_citations
from chitragupta.core.review._rewrite_place import Selected

_FENCED = re.compile(r"(`{3,}|~{3,})[^\n]*\n(?:(?!\1).*\n)*?\1[`~]*")
_MARKED = re.compile(r'"[^"]*"|“[^“”]*”')
_BLANK_LINE = re.compile(r"\n\s*\n")
_WORD = re.compile(r"\S*\w\S*")
_EDGE = re.compile(r"^\W+|\W+$")

_CLOSING = tuple(".!?;:,")
# An ellipsis, an escape or LaTeX spacing command, an HTML entity.
_NO_CLOSING = re.compile(r"(?:\.\.\.|\\.|&#?\w+;)\Z")
_ABBREVIATED = re.compile(r"\b(?:[^\W\d_]\.[^\W\d_]|al|cf|etc|vs)\.\Z", re.IGNORECASE)


def spoken(text: str) -> list[str]:
    found = _WORD.findall(without_citations(text).casefold())
    return [_EDGE.sub("", word) for word in found]


def bare(said: str, words: str) -> str:
    said = said.strip()
    if _FENCED.fullmatch(said):
        return said[said.index("\n") + 1 : said.rindex("\n")].strip()
    # The marks are the draft's own when the selected words had them.
    if _MARKED.fullmatch(said) and not _MARKED.fullmatch(words):
        return said[1:-1].strip()
    return said


def _closes(text: str, after: str) -> bool:
    if not text.endswith(_CLOSING) or _NO_CLOSING.search(text):
        return False
    # An abbreviation's stop is its own, but two stops never follow each other.
    return after.startswith(".") or not _ABBREVIATED.search(text)


def unclosed(held: Selected, reply: str) -> str:
    """`reply` without a closing mark the selected words did not have, when the sentence goes on."""
    if not held.trail.strip():
        return reply
    own = held.words[-1] if _closes(held.words, "") else ""
    while _closes(reply, held.trail) and reply[-1] != own:
        reply = reply[:-1].rstrip()
    return reply


def _broken(words: str, reply: str) -> bool:
    first, _, rest = reply.partition("\n")
    if not rest:
        return False
    # Selected words with no line break ask for a reply with none; an introduction ends in a colon.
    return "\n" not in words or first.rstrip().endswith(":") or bool(_BLANK_LINE.search(reply))


def _repeats(held: Selected, reply: str) -> bool:
    lead, trail, said = map(spoken, (held.lead, held.trail, reply))
    return (
        (bool(lead) and said[: len(lead)] == lead)
        or (bool(trail) and said[-len(trail) :] == trail)
        or _rewrite_cites.repeats(held.words, reply, held.lead, held.trail)
    )


def says_more(held: Selected, reply: str) -> bool:
    return _broken(held.words, reply) or _repeats(held, reply)
