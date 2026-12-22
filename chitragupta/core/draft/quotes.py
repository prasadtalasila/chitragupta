"""Where a quoted passage is in a text, white space folded: the text may be
hard-wrapped where the quote is not. The slice found is the text's own."""

import re

_WORD = re.compile(r"\w")


def _whole(text: str, start: int, end: int) -> bool:
    """Whether the slice cuts no word at either end."""
    return not any(
        _WORD.match(text, at - 1) and _WORD.match(text, at) for at in (start, end) if at > 0
    )


def find(text: str, quote: str) -> list[tuple[int, int]]:
    words = quote.split()
    if not words:
        return []
    # Not one lookahead pattern: `re` skips ahead by a literal prefix only without one, and a
    # page asks for 200 quotes at a time.
    pattern = re.compile(r"\s+".join(map(re.escape, words)))
    found, match = [], pattern.search(text)
    while match:
        if _whole(text, *match.span()):
            found.append(match.span())
        match = pattern.search(text, match.start() + 1)
    return found


def only(text: str, quote: str) -> tuple[int, int] | None:
    found = find(text, quote)
    return found[0] if len(found) == 1 else None
