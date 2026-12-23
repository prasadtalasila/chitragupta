"""Private-use characters a report quotes from a source, written as a `[U+E230]` marker.

No render font has them and a missing glyph is a build error, so `.md`/`.tex`/`.pdf` carry the
marker and the `.json` keeps the original.
"""

import re

_PRIVATE_USE = re.compile("[\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd]")


def _marker(char: str) -> str:
    return f"[U+{ord(char):04X}]"


def mark(text: str) -> tuple[str, list[str]]:
    """The marked text, and the markers used, once each, in code-point order."""
    found = sorted(set(_PRIVATE_USE.findall(text)))
    return _PRIVATE_USE.sub(lambda m: _marker(m.group(0)), text), [_marker(c) for c in found]


def note(markers: list[str]) -> str:
    count = len(markers)
    noun = "character" if count == 1 else "characters"
    return f"  note: {count} private-use {noun} no font can set shown as {', '.join(markers)}"
