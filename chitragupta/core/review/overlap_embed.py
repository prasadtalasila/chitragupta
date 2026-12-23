"""The embedding tier of the overlap scan: paraphrase detection by local alignment
(docs/PLAGIARISM-DESIGN.md).

Advisory only, permanently: vectors change with `[enrich].embedding_model`, so a finding is not
reproducible and may never block. Never searches the corpus: each section is scoped to the citekeys
its dossier records, as a corpus-wide threshold would re-detect the pipeline's own retrieval.
`unavailable_reason()` says what is missing, since an unbuilt tier and a clean one would otherwise
look identical.
"""

from dataclasses import dataclass

from chitragupta.core.review import overlap_align, overlap_segments
from chitragupta.core import overlap_chroma

from chitragupta.core.review.overlap_embed_scope import Scope, open_scope, unavailable_reason

__all__ = [
    "SECTION_LIMIT",
    "SHORTLIST_SOURCES",
    "Scope",
    "SectionAlignment",
    "align_draft",
    "open_scope",
    "report",
    "unavailable_reason",
]

# Cited sources aligned per section after the shortlist ranks them.
SHORTLIST_SOURCES = 5

# A cap, not a threshold. Per section because scores are not comparable across sections.
SECTION_LIMIT = 1


@dataclass(frozen=True)
class SectionAlignment:
    """`section` is the draft heading it was found under, which `report` ranks within."""

    section: str
    citekey: str
    page: int
    end_page: int
    score: float
    word_start: int
    word_end: int
    matched_words: int
    source_text: str


def align_draft(
    scope: Scope, sections: list[overlap_segments.DraftSection]
) -> list[SectionAlignment]:
    """Strongest first. Returned unnarrowed, because `_cites_source` needs every citekey that
    matched before `report` drops any.
    """
    # No lexical-overlap ceiling: `scan_findings` drops alignments a real exact/skip-gram finding
    # overlaps instead, and a ceiling would discard strong alignments.
    sources: dict[str, tuple[list[overlap_segments.SourceSentence], object]] = {}
    found = []
    for section in sections:
        # Before the shortlist's cap, or a source with nothing to compare takes a readable one's
        # place and the scan reads as run.
        readable = [key for key in section.citekeys if scope.sentences_of(key)]
        if not readable:
            continue
        vectors = scope.embedder.encode([s.text for s in section.sentences])
        for citekey in overlap_chroma.shortlist(
            scope.collection,
            scope.embedder,
            readable,
            " ".join(s.text for s in section.sentences),
            SHORTLIST_SOURCES,
            scope.source_vectors,
        ):
            if citekey not in sources:
                sources[citekey] = _encoded_source(scope, citekey)
            found += _align_section(scope, section, vectors, citekey, sources[citekey])
    found.sort(key=lambda a: (-a.score, a.citekey, a.word_start))
    return found


def _encoded_source(
    scope: Scope, citekey: str
) -> tuple[list[overlap_segments.SourceSentence], object]:
    segments = scope.sentences_of(citekey)
    return segments, scope.embedder.encode([s.text for s in segments])


def report(alignments: list[SectionAlignment]) -> list[SectionAlignment]:
    """Strongest first, one per draft span, capped at `SECTION_LIMIT`. A ranking, not a verdict: an
    incidental clause can outscore a real restatement, so no cutoff means anything.
    """
    kept: list[SectionAlignment] = []
    per_section: dict[str, int] = {}
    for alignment in alignments:
        if per_section.get(alignment.section, 0) >= SECTION_LIMIT:
            continue
        if any(
            other.word_start < alignment.word_end and alignment.word_start < other.word_end
            for other in kept
        ):
            continue
        kept.append(alignment)
        per_section[alignment.section] = per_section.get(alignment.section, 0) + 1
    return kept


def _align_section(
    scope: Scope,
    section: overlap_segments.DraftSection,
    draft_vectors,
    citekey: str,
    encoded: tuple[list[overlap_segments.SourceSentence], object],
) -> list[SectionAlignment]:
    source, source_vectors = encoded
    cosines = scope.embedder.similarity(draft_vectors, source_vectors)
    scores = [[value - overlap_align.TAU for value in row] for row in cosines]
    found = []
    for alignment in overlap_align.align(scores):
        draft_span = section.sentences[alignment.draft_start : alignment.draft_end]
        source_span = source[alignment.source_start : alignment.source_end]
        source_text = overlap_segments.joined(source_span)
        matched = overlap_segments.matched_words(section, alignment.matched)
        found.append(
            SectionAlignment(
                section=section.title,
                citekey=citekey,
                page=min(s.page for s in source_span),
                end_page=max(s.page for s in source_span),
                score=alignment.score,
                word_start=draft_span[0].word_start,
                word_end=draft_span[-1].word_end,
                matched_words=matched,
                source_text=source_text,
            )
        )
    return found
