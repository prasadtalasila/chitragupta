"""The word set a passage is matched on."""

from chitragupta.core.corpus import _tokens


def distinctive(text: str) -> set[str]:
    return set(_tokens.words(text, _tokens.DISTINCTIVE))
