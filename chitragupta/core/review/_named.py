"""Which citekeys a text names, and the refusal a comment or finding is left out with."""

import re

from chitragupta.core.draft import citation_gate

# A key no citation marks: in backticks, or bare in the text.
_KEY_SHAPED = re.compile(r"(?<![\w@])[A-Za-z][\w:-]*_(?:(?:19|20)\d\d[a-z]?|nodate)(?!\w)")


class LeftOut(ValueError):
    """Why a comment is not shown."""


def keys_of(text: str, latex: bool) -> list[str]:
    return citation_gate.extract_citekeys_from_line(text, latex=latex)


def named(text: str) -> list[str]:
    """In either format's citation or in none."""
    plain = text.replace("\\_", "_")
    found = [*keys_of(text, False), *keys_of(text, True), *_KEY_SHAPED.findall(plain)]
    return list(dict.fromkeys(found))
