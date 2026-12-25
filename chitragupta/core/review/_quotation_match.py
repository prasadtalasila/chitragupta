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
    """Slivers dropped: they match almost anywhere once flattened, so `locate` checks them as whole
    words instead. One piece can still be an elision at an end (#775); `locate` decides that.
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


def _locate(quote: str, passages: list[Passage]) -> tuple[str, list[int]] | None:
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


# What flattening discards and a misquote can change: numbers with their decimal point and sign,
# comparison and arithmetic operators, and letters outside a-z (`β` for `α`). Of NFKD text, where
# `≠` is `=` and a combining long solidus (U+0338), so a negated sign keeps its stroke.
_SIGN = re.compile(
    r"(?<![a-z0-9])[-−–]?\d+(?:[.,]\d+)*|[!<>]=|[<>=≤≥≈]\u0338|[<>=≤≥≠≈±×÷%+]|[^\W\d_a-z]"
)
_ALNUM = re.compile(r"[a-z0-9]")
_SPELLED = {"!=": "=\u0338", ">=": "≥", "<=": "≤"}
_THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")


def _signs(text: str) -> list[str]:
    """Of NFKD text, so an accent (a combining mark) is no sign; every minus is `-`, and `>=`,
    `<=`, `!=` are their one-character signs.
    """
    tokens = [_SPELLED.get(token, token) for token in _SIGN.findall(text)]
    return [_number(re.sub(r"^[−–]", "-", token)) for token in tokens]


def _number(token: str) -> str:
    """A comma is dropped only where it is surely a thousands separator (`1,200,000`, `1,200.5`),
    and read as a decimal point where it cannot be one (`1,5`). `1,200` could be either, so it
    stays as written: an unsure comma must make a quote absent, never found.
    """
    if "," not in token:
        return token
    digits = token.lstrip("-")
    if _THOUSANDS.fullmatch(digits):
        if digits.count(",") > 1 or "." in digits:
            return token.replace(",", "")
        return token
    return token.replace(",", ".")


def _inner(text: str) -> str:
    """From the first to the last character flattening keeps: the stretch a hit can vouch for."""
    kept = [m.start() for m in _ALNUM.finditer(text)]
    return text[kept[0] : kept[-1] + 1] if kept else ""


def _flat_map(text: str) -> tuple[str, list[int]]:
    """`flatten`'s stream of an NFKD-lowered text, and where each of its characters sits in it."""
    at = [m.start() for m in _ALNUM.finditer(text)]
    return "".join(text[i] for i in at), at


# A piece and whether its hit must start, and end, at a word boundary.
_Piece = tuple[str, bool, bool]


def _bounded(text: str, first: int, last: int, piece: _Piece) -> bool:
    _, starts, ends = piece
    if starts and first and text[first - 1].isalnum():
        return False
    return not (ends and last + 1 < len(text) and text[last + 1].isalnum())


def _signed_at(piece: _Piece, flat: str, at: list[int], text: str, start: int) -> int | None:
    """The end of the first hit at or after `start` whose own span carries `piece`'s signs, and
    sits on the word boundaries it needs.
    """
    needle, want = flatten(piece[0]), _signs(_inner(_normal(piece[0])))
    found = flat.find(needle, start)
    while found >= 0:
        end = found + len(needle)
        first, last = at[found], at[end - 1]
        if _signs(text[first : last + 1]) == want and _bounded(text, first, last, piece):
            return end
        found = flat.find(needle, found + 1)
    return None


def _normal(text: str) -> str:
    return unicodedata.normalize("NFKD", text).lower()


def _signed_in(pieces: list[_Piece], text: str) -> bool:
    flat, at = _flat_map(text)
    start: int | None = 0
    for piece in pieces:
        start = _signed_at(piece, flat, at, text, start)
        if start is None:
            return False
    return True


def _pieces(quote: str, tier: str) -> list[_Piece]:
    """Before flattening, so each elided piece's signs are compared on their own. A sliver is kept,
    as whole words on each side an elision's space or the quote's own edge leaves open: dropping it
    would vouch for words nobody found. A bracket touching it mid-word needs no boundary.
    """
    if tier.startswith("exact"):
        return [(quote, False, False)]
    edges = [0, *(i for cut in _ELISION.finditer(quote) for i in cut.span()), len(quote)]
    pieces = []
    for begin, end in zip(edges[::2], edges[1::2]):
        flat = flatten(quote[begin:end])
        if flat:
            short = len(flat) < SLIVER
            pieces.append(
                (quote[begin:end], short and _open(quote, begin - 1), short and _open(quote, end))
            )
    return pieces


def _open(quote: str, at: int) -> bool:
    """The quote's own edge, or a space an elision left: its word ends there."""
    return not 0 <= at < len(quote) or quote[at].isspace()


def locate(quote: str, passages: list[Passage]) -> tuple[str, list[int]] | None:
    """`_locate`'s hit, kept only where the matched span itself carries the quote's numbers,
    operators and non-Latin letters, and an elided quote's short pieces as words: elsewhere on the
    page proves nothing.
    """
    found = _locate(quote, passages)
    if found is None:
        return None
    tier = found[0]
    pieces = _pieces(quote, tier)
    slivers = len(pieces) > len(fragments(quote)) and tier.startswith("elided")
    if not slivers and not _signs(_inner(_normal(quote))):
        return found
    size = 1 if tier in ("exact", "elided") else ADJACENT
    streams = [(p.page, _normal(strip_markers(p.text or ""))) for p in passages]
    for start in range(len(streams) - size + 1):
        run = streams[start : start + size]
        if _signed_in(pieces, "\n".join(text for _, text in run)):
            return tier, _windows(run, size)[0][0]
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
