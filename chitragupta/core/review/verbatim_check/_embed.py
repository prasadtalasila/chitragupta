"""Tier 3: embedding-based paraphrase detection by local alignment over sentence embeddings."""

from pathlib import Path

from chitragupta.core.overlap import chroma
from chitragupta.core.review import overlap_embed, overlap_segments
from chitragupta.core.review.verbatim_check._allowlist import _mask_allowlisted
from chitragupta.core.review.verbatim_check._context import ScanContext
from chitragupta.core.review.verbatim_check._shared import (
    _aligned_citekeys,
    _cites_source,
    _line_at,
    _run_is_quoted,
    finding_id,
)


def _embed_tier_findings(
    draft: str | Path, ctx: ScanContext, lexical_findings: list[dict]
) -> tuple[list[dict], int, list[dict]]:
    """The third return value is what this run does not cover, `[{"reason": str, "partial": bool},
    ...]`: `partial: False` when the tier could not run, `True` when part of the draft was left
    uncompared (#499). `lexical_findings` (the other two tiers) must be applied before `report()`'s
    cap.
    """
    scope, reason = overlap_embed.open_scope(Path(draft))
    if scope is None:
        return [], 0, [{"reason": reason, "partial": False}]
    try:
        return _findings_within(scope, ctx, lexical_findings)
    finally:
        # Whoever acquired the scope releases it, on every path (#516).
        scope.close()


def _findings_within(
    scope: overlap_embed.Scope, ctx: ScanContext, lexical_findings: list[dict]
) -> tuple[list[dict], int, list[dict]]:
    """Split so the caller owns the scope."""
    sections, unmatched = overlap_segments.draft_sections(
        ctx.text,
        [(w.char, w.char_end) for w in ctx.words],
        scope.citekeys_by_section,
        latex=ctx.latex,
    )
    if not sections:
        # The dossier's sections match no heading here: say so rather than report a clean scan.
        return (
            [],
            0,
            [
                {
                    "reason": (
                        "the draft's headings and its dossier's sections.md do not agree "
                        "on a single section -- regenerate it with `python -m "
                        "chitragupta.draft dossier sections <draft> --citekeys --write`"
                    ),
                    "partial": False,
                }
            ],
        )

    reasons = _coverage_reasons(scope, sections, unmatched)
    if any(not entry["partial"] for entry in reasons):
        return [], 0, reasons

    alignments = overlap_embed.align_draft(scope, sections)
    # Map from *every* alignment, before `report` drops the weaker sources matching the same
    # passage, or a correctly cited paragraph would show `UNCITED SOURCE` whenever the strongest
    # match is a paper it omits.
    citekeys_at_position = _embed_citekeys_at_positions(alignments)

    # Drop the other tiers' duplicates *before* `report()`'s per-section cap (#499), or a verbatim
    # quote takes the cap slot and the paraphrase elsewhere is lost. Overlap, not containment: an
    # embedding passage normally contains the lexical span.
    alignments = [
        a
        for a in alignments
        if not any(
            other["citekey"] == a.citekey
            and other["start"] < a.word_end
            and a.word_start < other["start"] + other["span_words"]
            for other in lexical_findings
        )
    ]

    findings = []
    suppressed = 0
    for alignment in overlap_embed.report(alignments):
        span_words = alignment.word_end - alignment.word_start
        if span_words < ctx.min_run:
            continue
        if ctx.allowlist:
            mask = _mask_allowlisted(
                ctx.word_strs[alignment.word_start : alignment.word_end], ctx.allowlist
            )
            if span_words - sum(mask) < ctx.min_run:
                suppressed += 1
                continue
        findings.append(_embed_finding(ctx, alignment, citekeys_at_position))
    return findings, suppressed, reasons


def _unreadable_reasons(scope: overlap_embed.Scope, cited: set[str]) -> list[dict]:
    """`partial: False` when no cited source can be compared, so the run is not dated as a full
    one.
    """
    unreadable = [key for key in cited if not scope.sentences_of(key)]
    if not unreadable:
        return []
    partial = len(unreadable) < len(cited)
    counted = (
        f"{len(unreadable)} of {len(cited)} cited source(s) have no"
        if partial
        else f"none of the {len(cited)} cited source(s) has a"
    )
    return [
        {
            "reason": (
                f"{counted} usable passage sidecar, which is where this tier reads a source's "
                "sentences -- run `python -m chitragupta.enrich --stages docling` to write them"
            ),
            "partial": partial,
        }
    ]


def _coverage_reasons(
    scope: overlap_embed.Scope, sections: list[overlap_segments.DraftSection], unmatched: int
) -> list[dict]:
    """Separate entries because a renamed heading, a grown corpus and an unparsed source have
    different fixes.
    """
    cited = {key for section in sections for key in section.citekeys}
    reasons = _unreadable_reasons(scope, cited)
    if any(not entry["partial"] for entry in reasons):
        return reasons
    if unmatched:
        # The denominator is `scope.citekeys_by_section`: `sections` omits matched headings with no
        # usable prose.
        reasons.append(
            {
                "reason": (
                    f"{unmatched} of {len(scope.citekeys_by_section)} section(s) the "
                    "dossier's sections.md records citekeys for could not be matched to "
                    "this draft's own headings -- probably renamed since `python -m "
                    "chitragupta.draft dossier sections <draft> --citekeys --write` last ran; "
                    "only the matched section(s) below were scanned"
                ),
                "partial": True,
            }
        )
    stale = chroma.absent_citekeys(scope.collection, cited)
    if stale:
        reasons.append(
            {
                "reason": (
                    f"{len(stale)} cited source(s) have no chunks in the embedded corpus "
                    "-- run `python -m chitragupta.enrich` to catch reuse from them"
                ),
                "partial": True,
            }
        )
    return reasons


def _embed_citekeys_at_positions(
    alignments: list[overlap_embed.SectionAlignment],
) -> dict[int, set[str]]:
    """A paragraph citing any one of several sources stating the same thing is correctly
    attributed.
    """
    at_position: dict[int, set[str]] = {}
    for alignment in alignments:
        for j in range(alignment.word_start, alignment.word_end):
            at_position.setdefault(j, set()).add(alignment.citekey)
    return at_position


def _embed_finding(
    ctx: ScanContext,
    alignment: overlap_embed.SectionAlignment,
    citekeys_at_position: dict[int, set[str]],
) -> dict:
    start, end = alignment.word_start, alignment.word_end
    run_words = ctx.words[start:end]
    char_start, char_end = run_words[0].char, run_words[-1].char_end
    fragment = " ".join(ctx.word_strs[start:end])
    run_paragraphs = {w.paragraph for w in run_words}
    return {
        "id": finding_id(alignment.citekey, alignment.page, fragment),
        "citekey": alignment.citekey,
        "page": alignment.page,
        "end_page": alignment.end_page,
        "span_words": end - start,
        "matched_words": alignment.matched_words,
        "start": start,
        "line": _line_at(ctx.newlines, char_start),
        "char_start": char_start,
        "char_end": char_end,
        "draft_text": ctx.text[char_start:char_end],
        "fragment": fragment,
        "context": " ".join(ctx.word_strs[max(0, start - 6) : min(len(ctx.word_strs), end + 6)]),
        "cites_source": _cites_source(
            start, end, run_paragraphs, ctx.paragraph_citekeys, citekeys_at_position
        ),
        "quoted": _run_is_quoted(run_words),
        "tier": "embedding",
        # 1-based, for people; it survives edits above the run that move `line` and `char_start`.
        "paragraph": min(run_paragraphs) + 1,
        "end_paragraph": max(run_paragraphs) + 1,
        # Unlike the other tiers, `fragment` (the draft's words) differs from the source here, so
        # both are shown.
        "source_text": alignment.source_text,
        # Rounded where built, so the JSON and Markdown agree.
        "score": round(alignment.score, 3),
        "aligned_citekeys": _aligned_citekeys(start, end, citekeys_at_position),
    }
