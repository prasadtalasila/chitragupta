"""Line lookup, finding identity, and the citing/quoting checks all three detection tiers share."""

import bisect
import hashlib
import re

from chitragupta.core.review.verbatim_check._masking import _DraftWord


def _newline_offsets(text: str) -> list[int]:
    return [m.start() for m in re.finditer("\n", text)]


def _line_at(newlines: list[int], pos: int) -> int:
    """1-based; a newline ends the line it sits on (`bisect_left`)."""
    return bisect.bisect_left(newlines, pos) + 1


def finding_id(citekey: str, page: int, fragment: str) -> str:
    """Position-free, or repairing one finding would rename the rest. `page` is the run's start
    page, so a run that merges differently is a different finding. Identical runs from one page
    share an id; `recheck` then understates progress.
    """
    digest = hashlib.sha256(f"{citekey}\x00{page}\x00{fragment}".encode())
    return digest.hexdigest()[:12]


def _citekeys_at_positions(groups: dict[tuple[str, int], dict[int, int]]) -> dict[int, set[str]]:
    """Draft position -> every citekey with a posting there."""
    at_position = {}
    for (citekey, _diagonal), pos_pages in groups.items():
        for j in pos_pages:
            at_position.setdefault(j, set()).add(citekey)
    return at_position


def _aligned_citekeys(start: int, end: int, citekeys_at_position: dict[int, set[str]]) -> list[str]:
    span_citekeys = set()
    for j in range(start, end):
        span_citekeys |= citekeys_at_position.get(j, set())
    return sorted(span_citekeys)


def _cites_source(
    start: int,
    end: int,
    run_paragraphs: set[int],
    paragraph_citekeys: list[set[str]],
    citekeys_at_position: dict[int, set[str]],
) -> bool:
    """*Any* citekey that matches somewhere in `[start, end)`, not only this finding's own: a
    definition several papers reproduce is correctly attributed to any one of them (#162).
    Paragraphs and positions are both unioned, since a run can cross a paragraph break.
    """
    span_citekeys = set(_aligned_citekeys(start, end, citekeys_at_position))
    return any(span_citekeys & paragraph_citekeys[p] for p in run_paragraphs)


def _run_is_quoted(run_words: list[_DraftWord]) -> bool:
    """`any`, not `all`: a matched span routinely opens a word or two before the quote mark (#189).
    The span is not narrowed, which would change every `finding_id`.
    """
    return any(w.quoted for w in run_words)
