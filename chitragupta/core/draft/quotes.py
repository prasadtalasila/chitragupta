"""Where a quoted passage is in a text, white space folded: the text may be
hard-wrapped where the quote is not. The slice found is the text's own."""

import re


def find(text: str, quote: str) -> list[tuple[int, int]]:
    words = quote.split()
    if not words:
        return []
    pattern = r"\s+".join(map(re.escape, words))
    return [match.span(1) for match in re.finditer(f"(?=({pattern}))", text)]


def only(text: str, quote: str) -> tuple[int, int] | None:
    found = find(text, quote)
    return found[0] if len(found) == 1 else None
