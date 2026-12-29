"""Reading a built `CorpusIndex`: a pure lookup, no cache or ledger."""

from bisect import bisect_left, bisect_right

from chitragupta.core.overlap._corpus_index import CorpusIndex


def pages_for_gram(index: CorpusIndex, gram_hash: int, citekey: "str | None" = None) -> list[int]:
    """Every distinct page, ascending. Kept with no production caller: it holds the deduplication
    the next one needs.
    """
    lo = bisect_left(index.grams, gram_hash)
    hi = bisect_right(index.grams, gram_hash, lo=lo)
    matched_pages = set()
    for i in range(lo, hi):
        if citekey is not None and index.citekeys[index.citekey_ids[i]] != citekey:
            continue
        matched_pages.add(index.pages[i])
    return sorted(matched_pages)


def postings_for_gram(index: CorpusIndex, gram_hash: int) -> list[tuple[str, int, int]]:
    """Undeduped, in merge order: `verbatim_check` needs `token_position` to align a run."""
    lo = bisect_left(index.grams, gram_hash)
    hi = bisect_right(index.grams, gram_hash, lo=lo)
    return [
        (index.citekeys[index.citekey_ids[i]], index.pages[i], index.positions[i])
        for i in range(lo, hi)
    ]
