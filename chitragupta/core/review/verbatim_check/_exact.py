"""Tier 1: exact contiguous n-gram matches against the corpus-wide index."""

from chitragupta.core import overlap
from chitragupta.core.review.verbatim_check._allowlist import _mask_allowlisted
from chitragupta.core.review.verbatim_check._context import ScanContext
from chitragupta.core.review.verbatim_check._merge import _merge_runs
from chitragupta.core.review.verbatim_check._shared import (
    _citekeys_at_positions,
    _aligned_citekeys,
    _cites_source,
    _line_at,
    _run_is_quoted,
    finding_id,
)


def _exact_tier_findings(ctx: ScanContext) -> tuple[list[dict], int]:
    """Source positions are global (#131), so a run across a page break keeps one diagonal and
    merges.
    """
    index = overlap.build_corpus_index()
    if ctx.min_run < index.n:
        raise ValueError(
            f"--min-run must be >= {index.n} (the corpus index's own n-gram "
            "size, chitragupta.core.overlap.DEFAULT_N) -- a shorter run cannot be "
            "detected without rebuilding the whole corpus index at a "
            "different n. Change the index's n, not this flag, if that is "
            "really what's needed."
        )

    n = index.n
    draft_hashes = overlap.gram_hashes(ctx.word_strs, n)

    # (citekey, diagonal) -> {draft position: source page}. Not keyed on page, which would split
    # runs across a page break (#131).
    groups = {}
    for j, gh in enumerate(draft_hashes):
        for citekey, page, src_pos in overlap.postings_for_gram(index, gh):
            groups.setdefault((citekey, src_pos - j), {})[j] = page

    return _exact_findings_from_groups(ctx, groups, n)


def _exact_findings_from_groups(
    ctx: ScanContext, groups: dict[tuple[str, int], dict[int, int]], n: int
) -> tuple[list[dict], int]:
    citekeys_at_position = _citekeys_at_positions(groups)
    findings = []
    suppressed = 0
    for (citekey, _diagonal), pos_pages in groups.items():
        for run in _merge_runs(list(pos_pages), ctx.gap, n):
            start, end = run[0], run[-1] + n
            span_words = end - start
            if span_words < ctx.min_run:
                continue
            if ctx.allowlist:
                mask = _mask_allowlisted(ctx.word_strs[start:end], ctx.allowlist)
                if span_words - sum(mask) < ctx.min_run:
                    suppressed += 1
                    continue
            findings.append(_exact_finding(ctx, run, citekey, pos_pages, n, citekeys_at_position))
    return findings, suppressed


def _exact_finding(
    ctx: ScanContext,
    run: list[int],
    citekey: str,
    pos_pages: dict[int, int],
    n: int,
    citekeys_at_position: dict[int, set[str]],
) -> dict:
    start, end = run[0], run[-1] + n
    matched_words = len({idx for p in run for idx in range(p, p + n)})
    run_words = ctx.words[start:end]
    char_start, char_end = run_words[0].char, run_words[-1].char_end
    fragment = " ".join(ctx.word_strs[start:end])
    run_paragraphs = {w.paragraph for w in run_words}
    cites_source = _cites_source(
        start, end, run_paragraphs, ctx.paragraph_citekeys, citekeys_at_position
    )
    run_pages = [pos_pages[p] for p in run]
    # One value, so `finding_id` and the payload cannot disagree.
    page = min(run_pages)
    return {
        "id": finding_id(citekey, page, fragment),
        "citekey": citekey,
        "page": page,
        "end_page": max(run_pages),
        "span_words": end - start,
        "matched_words": matched_words,
        "start": start,
        # 1-based, in the original text.
        "line": _line_at(ctx.newlines, char_start),
        "char_start": char_start,
        "char_end": char_end,
        "draft_text": ctx.text[char_start:char_end],
        "fragment": fragment,
        "context": " ".join(ctx.word_strs[max(0, start - 6) : min(len(ctx.word_strs), end + 6)]),
        "cites_source": cites_source,
        "quoted": _run_is_quoted(run_words),
        "tier": "exact",
        # 1-based; survives edits above the run that move `line`.
        "paragraph": min(run_paragraphs) + 1,
        "end_paragraph": max(run_paragraphs) + 1,
        # `None`, not 0.0 ("aligned, badly"): every finding carries every published field, and this
        # tier has no similarity score.
        "score": None,
        # `fragment` already is the source text here.
        "source_text": None,
        "aligned_citekeys": _aligned_citekeys(start, end, citekeys_at_position),
    }
