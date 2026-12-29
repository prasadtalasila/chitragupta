"""Deterministic light-paraphrase detection via stemmed skip-grams (docs/PLAGIARISM-DESIGN.md)."""

from chitragupta.core import overlap
from chitragupta.core.overlap import skipgram
from chitragupta.core.review.verbatim_check import _source_text
from chitragupta.core.review.verbatim_check._allowlist import _mask_allowlisted_stemmed
from chitragupta.core.review.verbatim_check._context import ScanContext
from chitragupta.core.review.verbatim_check._merge import _merge_spans
from chitragupta.core.review.verbatim_check._shared import (
    _aligned_citekeys,
    _cites_source,
    _line_at,
    _run_is_quoted,
    finding_id,
)


def _skipgram_tier_findings(ctx: ScanContext) -> tuple[list[dict], int]:
    """A posting is a whole `(start, end)` window, so the diagonal comes from each window's start.
    `matched_words` counts only family members a matched window touched. Advisory only.
    """
    index = skipgram.build_corpus_index()
    n = index.n

    groups = {}
    for gh, start_j, end_j in skipgram.skipgram_postings(ctx.word_strs, n):
        for citekey, page, src_pos in overlap.postings_for_gram(index, gh):
            groups.setdefault((citekey, src_pos - start_j), []).append((start_j, end_j, page))

    return _skipgram_findings_from_groups(ctx, groups)


def _skipgram_findings_from_groups(
    ctx: ScanContext, groups: dict[tuple[str, int], list[tuple[int, int, int]]]
) -> tuple[list[dict], int]:
    """One finding per id (#180): a repeating source table puts the same window on several
    diagonals, yielding findings identical in every published field.
    """
    citekeys_at_position = _skipgram_citekeys_at_positions(groups)
    findings = []
    seen_ids = set()
    suppressed = 0
    for (citekey, diagonal), spans in groups.items():
        for merged in _merge_spans(spans, ctx.gap):
            start, end, _members = merged
            span_words = end - start
            if span_words < ctx.min_run:
                continue
            if ctx.allowlist:
                mask = _mask_allowlisted_stemmed(ctx.word_strs[start:end], ctx.allowlist)
                if span_words - sum(mask) < ctx.min_run:
                    suppressed += 1
                    continue
            finding = _skipgram_finding(ctx, merged, citekey, diagonal, citekeys_at_position)
            if finding["id"] in seen_ids:
                continue
            seen_ids.add(finding["id"])
            findings.append(finding)
    return findings, suppressed


def _skipgram_citekeys_at_positions(
    groups: dict[tuple[str, int], list[tuple[int, int, int]]],
) -> dict[int, set[str]]:
    citekeys_at_position = {}
    for (citekey, _diagonal), spans in groups.items():
        for start_j, end_j, _page in spans:
            for j in range(start_j, end_j):
                citekeys_at_position.setdefault(j, set()).add(citekey)
    return citekeys_at_position


def _skipgram_matched_positions(
    members: list[tuple[int, int, int]], word_strs: list[str]
) -> set[int]:
    """The evidence `matched_words` counts: same-parity, non-stopword positions a matched window
    touched, not everything merged in between.
    """
    matched_positions = set()
    for m_start, m_end, _page in members:
        parity = m_start % 2
        for p in range(m_start, m_end):
            if p % 2 == parity and word_strs[p] not in skipgram.STOPWORDS:
                matched_positions.add(p)
    return matched_positions


def _skipgram_finding(
    ctx: ScanContext,
    merged: tuple[int, int, list[tuple[int, int, int]]],
    citekey: str,
    diagonal: int,
    citekeys_at_position: dict[int, set[str]],
) -> dict:
    start, end, members = merged
    matched_positions = _skipgram_matched_positions(members, ctx.word_strs)
    run_words = ctx.words[start:end]
    char_start, char_end = run_words[0].char, run_words[-1].char_end
    fragment = " ".join(ctx.word_strs[start:end])
    run_paragraphs = {w.paragraph for w in run_words}
    cites_source = _cites_source(
        start, end, run_paragraphs, ctx.paragraph_citekeys, citekeys_at_position
    )
    pages = [m[2] for m in members]
    page = min(pages)
    return {
        "id": finding_id(citekey, page, fragment),
        "citekey": citekey,
        "page": page,
        "end_page": max(pages),
        "span_words": end - start,
        "matched_words": len(matched_positions),
        "start": start,
        "line": _line_at(ctx.newlines, char_start),
        "char_start": char_start,
        "char_end": char_end,
        "draft_text": ctx.text[char_start:char_end],
        "fragment": fragment,
        "context": " ".join(ctx.word_strs[max(0, start - 6) : min(len(ctx.word_strs), end + 6)]),
        "cites_source": cites_source,
        "quoted": _run_is_quoted(run_words),
        "tier": "skip-gram",
        # 1-based; survives edits above the run that move `line`.
        "paragraph": min(run_paragraphs) + 1,
        "end_paragraph": max(run_paragraphs) + 1,
        # `None`, not 0.0: this deterministic tier has no similarity score.
        "score": None,
        # Unlike the exact tier, a stemmed match means the wording differs, so the source side is
        # recovered via the constant diagonal; `None` when the parsed text is gone.
        "source_text": _source_text.source_span(citekey, start + diagonal, end + diagonal),
        "aligned_citekeys": _aligned_citekeys(start, end, citekeys_at_position),
    }
