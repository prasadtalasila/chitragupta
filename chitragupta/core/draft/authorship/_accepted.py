"""An agent's suggestions a person accepted, replayed as the agent's own steps.

The page that held a suggestion names it in the Save; nothing else keeps it.
"""

import re
from collections.abc import Iterator, Sequence
from typing import Any, NamedTuple

from chitragupta.core.draft import quotes

RUN_ID = re.compile(r"r[0-9a-f]{12}")


class Accepted(NamedTuple):
    id: str
    quote: str
    text: str
    run: str
    harness: str
    session: str


def accepted_of(raw: Any) -> list[Accepted]:
    """A waiting Save's acceptances; one that makes no sense loses its credit, not the Save."""
    if not isinstance(raw, list):
        return []
    found = []
    for one in raw:
        values = [one.get(name) for name in Accepted._fields] if isinstance(one, dict) else []
        if values and all(isinstance(value, str) for value in values):
            found.append(Accepted(*values))
    return [one for one in found if RUN_ID.fullmatch(one.run)]


def _undone(before: str, after: str, one: Accepted) -> bool:
    """Counted, not looked for: a cut's words are inside its quote, and a
    rewrite's can be elsewhere in the draft."""

    def many(text: str, words: str) -> int:
        return len(quotes.find(text, words))

    kept = many(after, one.quote) >= many(before, one.quote)
    return kept and many(after, one.text) <= many(before, one.text)


def replays(
    before: str, after: str, accepted: Sequence[Accepted]
) -> Iterator[tuple[Accepted, str]]:
    """Each suggestion with the text it made of the one before it. One whose
    quote is not there exactly once, or that was undone, is the person's."""
    text = before
    for one in accepted:
        found = quotes.only(text, one.quote)
        if found is None or _undone(before, after, one):
            continue
        text = text[: found[0]] + one.text + text[found[1] :]
        yield one, text
