"""A citation just beside the selected words belongs to the text around them."""

import re

from chitragupta.core.draft.style_edits import citation_spans

_CLOSING = re.compile(r"[\s.,;:!?)\]}\"'”’]*")


def _found(text: str) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(citation_spans(text)):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def holds(text: str) -> bool:
    return bool(_found(text))


def _last(text: str) -> str | None:
    found = _found(text)
    if found and _CLOSING.fullmatch(text[found[-1][1] :]):
        return text[slice(*found[-1])]
    return None


def _first(text: str) -> str | None:
    found = _found(text)
    return text[slice(*found[0])] if found else None


def _opening(text: str) -> str | None:
    found = _found(text)
    return text[slice(*found[0])] if found and not text[: found[0][0]].strip() else None


def _mine(words: str, reply: str, lead: str, trail: str) -> tuple[bool, bool]:
    return (
        _last(reply) is not None
        and _last(reply) == _opening(trail)
        and _last(words) != _last(reply),
        _first(reply) is not None
        and _first(reply) == _last(lead)
        and _first(words) != _first(reply),
    )


def repeats(words: str, reply: str, lead: str, trail: str) -> bool:
    return any(_mine(words, reply, lead, trail))
