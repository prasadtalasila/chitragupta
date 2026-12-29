"""The author's own abstract, lifted out of the structural passage sidecar: extraction, never
summarisation.

The guards withhold rather than trim: a false negative costs a reader one look at the parsed text, a
false positive publishes non-abstract text as the authors'. Stdlib only: tldr.py is a tier-1
command.
"""

import re

from chitragupta.core.corpus import passages

# Distinct from None: "no abstract" is about the paper, "no sidecar" is not. Compare with `is`,
# never `==`: it is a `str`, and a real body is always a fresh object.
UNKNOWN = "unknown"

# Anchored at both ends: "Abstract syntax tree" is not one.
_HEADING = re.compile(r"^(\d+\s*[.)]?\s*)?abstract\s*[:.—-]?$", re.I)

# The group keeps the body's first character.
_INLINE = re.compile(r"^abstract\s*[:.—-]?\s+(\S)", re.I)

# What ends an abstract when no `section_header` does. Not shared with core/corpus/enrich/:
# importing it would break the stdlib-only boundary.
_STOP = re.compile(r"^(keywords?|key words|index terms|\d*\s*\.?\s*introduction)\b", re.I)

# No `list_item`: it pulls in a following table of contents.
_PROSE = ("text", "paragraph")

MAX_LEAD_ITEMS = 40
MAX_BODY_ITEMS = 3
MIN_BODY_WORDS = 40
MAX_BODY_WORDS = 400


def _opener(found: list) -> tuple[int, list[str]] | None:
    """None if no marker sits within the lead window."""
    for i, passage in enumerate(found[:MAX_LEAD_ITEMS]):
        text = (passage.text or "").strip()
        if passage.label == "section_header" and _HEADING.match(text):
            return i + 1, []
        if _INLINE.match(text) and passage.label in (*_PROSE, "section_header"):
            return i + 1, [_INLINE.sub(r"\1", text, count=1)]
    return None


def _body(found: list, start: int, body: list[str]) -> str:
    for passage in found[start:]:
        if len(body) >= MAX_BODY_ITEMS:
            break
        text = (passage.text or "").strip()
        if passage.label == "section_header" or _STOP.match(text):
            break
        # Captions and formulas are interleaved by page position, so one inside the span does not
        # end the abstract.
        if passage.label in _PROSE and text:
            body.append(text)
    return " ".join(body)


def extract_from(found: list) -> str | None:
    """Lets a caller choose the sidecar itself without a second copy of the guards. Never returns
    `UNKNOWN`.
    """
    opener = _opener(found)
    if opener is None:
        return None
    text = _body(found, *opener)
    if not MIN_BODY_WORDS <= len(text.split()) <= MAX_BODY_WORDS:
        return None
    return text


def extract(citekey: str) -> str | None:
    """None if the paper has none, `UNKNOWN` if there is no structural sidecar to look in."""
    found = passages.structural_passages(citekey)
    if found is None:
        return UNKNOWN
    return extract_from(found)
