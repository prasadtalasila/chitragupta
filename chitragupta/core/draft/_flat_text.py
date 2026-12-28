"""Text reduced to one stream of `[a-z0-9]`, so hyphenation, ligatures, whitespace and quote style
cannot stop a match.
"""

import re
import unicodedata

# Numeric-only: stripping `[sic]` would eat content a quote may carry.
_REFERENCE_MARKER = re.compile(r"\[[\d\s,;–—-]+\]")

# Flattened length below which a fragment is a sliver. Not tuned; a larger value drops short real
# anchors.
SLIVER = 8


def flatten(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", text).lower())


def strip_markers(text: str) -> str:
    return _REFERENCE_MARKER.sub(" ", text)
