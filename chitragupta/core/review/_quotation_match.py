"""Whether a span appears in a source: one normalised character stream, `[a-z0-9]` after NFKD,
compared with `str.find`, so hyphenation, ligatures, whitespace and quote style cannot cause a miss.
NFKD, not NFKC, which leaves `é` precomposed so the filter deletes it. The stated cost: `"the
rapist"` and `"therapist"` flatten alike.

Matched per passage, never over a concatenated document: flattening fuses passage seams, so a
straddling span would match and report a wrong page. The one widening, `ADJACENT` pairs, is bounded
by construction.
"""

import re
import unicodedata
from dataclasses import dataclass, field

from chitragupta.core.draft.passages import Passage, distinctive

# Numeric-only: stripping `[sic]` would eat content a quote may carry.
_REFERENCE_MARKER = re.compile(r"\[[\d\s,;–—-]+\]")

# Both mean "the source differs here": cut out, surrounding pieces aligned.
_ELISION = re.compile(r"\s*(?:\[[^\]]*\]|\.\.\.|…)\s*")

# Flattened length below which a fragment is a sliver. Not tuned; a larger value drops short real
# anchors.
SLIVER = 8

# The bound *is* the safety property (see the module docstring).
ADJACENT = 2


def flatten(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", text).lower())


def strip_markers(text: str) -> str:
    return _REFERENCE_MARKER.sub(" ", text)


def fragments(quote: str) -> list[str]:
    """Slivers dropped. One piece can still be an elision at an end (#775); `locate` decides
    that.
    """
    pieces = [flatten(piece) for piece in _ELISION.split(quote)]
    return [piece for piece in pieces if len(piece) >= SLIVER]


def _ordered_in(pieces: list[str], haystack: str) -> bool:
    at = 0
    for piece in pieces:
        found = haystack.find(piece, at)
        if found < 0:
            return False
        at = found + len(piece)
    return True


def _windows(streams: list[tuple[int | None, str]], size: int) -> list[tuple[list[int], str]]:
    """Takes pre-flattened streams so NFKD, the expensive part, runs once per passage rather than
    per window size.
    """
    found = []
    for start in range(len(streams) - size + 1):
        run = streams[start : start + size]
        pages: list[int] = []
        for page, _ in run:
            if page is not None and page not in pages:
                pages.append(page)
        found.append((pages, "".join(stream for _, stream in run)))
    return found


def locate(quote: str, passages: list[Passage]) -> tuple[str, list[int]] | None:
    """Every exact tier precedes every elided one: a span contiguous across two passages must not be
    reported as an alignment around an ellipsis.
    """
    needle = flatten(quote)
    if not needle:
        return None
    streams = [(p.page, flatten(strip_markers(p.text or ""))) for p in passages]
    windows = {size: _windows(streams, size) for size in (1, ADJACENT)}
    for size, tier in ((1, "exact"), (ADJACENT, "exact-pair")):
        for pages, haystack in windows[size]:
            if needle in haystack:
                return tier, pages
    pieces = fragments(quote)
    # One fragment is still an elided match when the quote has an elision at an end (#775).
    # `_ELISION.search`, not `len(pieces) == 1` alone, so an elision-free quote stays `absent`
    # rather than being relabelled `elided`.
    least = 1 if _ELISION.search(quote) else 2
    if len(pieces) < least:
        return None
    for size, tier in ((1, "elided"), (ADJACENT, "elided-pair")):
        for pages, haystack in windows[size]:
            if _ordered_in(pieces, haystack):
                return tier, pages
    return None


def near_miss(quote: str, passages: list[Passage]) -> tuple[float, int | None]:
    """Tells a lightly edited quote apart from a fabricated one. Scored on unstripped words:
    `passages.distinctive` drops words of two characters, so a marker like `30` cannot inflate it.
    """
    keys = distinctive(quote)
    if not keys:
        return 0.0, None
    best = (0.0, None)
    for passage in passages:
        share = len(keys & passage.words) / len(keys)
        if share > best[0]:
            best = (share, passage.page)
    return best


@dataclass
class Checked:
    citekey: str
    quote: str
    verdict: str
    tier: str | None = None
    pages: list[int] = field(default_factory=list)
    near_miss_page: int | None = None
    near_miss_score: float = 0.0
    reason: str | None = None
    # Its place among its block's distinct `quote:` lines (#1174).
    index: int = 1
    of: int = 1
    origin: str = "dossier"


def check_one(citekey: str, quote: str, found: list, reason: str | None) -> Checked:
    """A source without reading-ordered text is `unverifiable` before comparing, not `absent` after;
    the near-miss page is still reported, so a human knows which page to open.
    """
    quotable = [p for p in found if p.quotable]
    if not quotable:
        score, page = near_miss(quote, found)
        return Checked(
            citekey,
            quote,
            "unverifiable",
            near_miss_page=page,
            near_miss_score=round(score, 3),
            reason=reason or "no reading-ordered passages -- only page-level text",
        )
    located = locate(quote, quotable)
    if located is not None:
        tier, pages = located
        return Checked(citekey, quote, "found", tier=tier, pages=pages)
    score, page = near_miss(quote, quotable)
    return Checked(citekey, quote, "absent", near_miss_page=page, near_miss_score=round(score, 3))
