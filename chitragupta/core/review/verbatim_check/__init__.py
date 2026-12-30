"""How much wording a draft shares with its sources, and on which page. Never a gate, no write lock.
This package has no `__main__` block: command surfaces stay one level deep (docs/ARCHITECTURE.md).
"""

from chitragupta.core.review.verbatim_check._allowlist import (
    _load_allowlist_phrases,
    _mask_allowlisted,
    _mask_allowlisted_stemmed,
)
from chitragupta.core.review.verbatim_check._baseline import _BASELINE_FIELDS, load_baseline
from chitragupta.core.review.verbatim_check._corpus import norm, pages, pdf_path, sentences_citing
from chitragupta.core.review.verbatim_check._lexical_reach import LEXICAL_TIERS
from chitragupta.core.review.verbatim_check._masking import (
    _lower_offsets,
    _mask_for_scan,
    _paragraphs,
    _quote_char_spans,
    _tokenize_draft,
)
from chitragupta.core.review.verbatim_check._merge import _merge_runs, _merge_spans
from chitragupta.core.review.verbatim_check._overlap import (
    VerbatimLocatePayload,
    VerbatimOverlapPayload,
    build_verbatim_locate,
    build_verbatim_overlap,
)
from chitragupta.core.review.verbatim_check._recheck import (
    VerbatimRecheckPayload,
    build_verbatim_recheck,
    recheck_findings,
    recheck_payload,
)
from chitragupta.core.review.verbatim_check._scan import (
    LONG_RUN_WORDS,
    ScanResult,
    TierNotRun,
    _PAYLOAD_FIELDS,
    _bucket,
    _bucket_title,
    published,
    scan_findings,
)
from chitragupta.core.review.verbatim_check._scan_notes import (
    draft_position,
    finding_flags,
    not_run_lines,
    page_range,
    tier_note,
    words_note,
)
from chitragupta.core.review.verbatim_check._scan_cmd import (
    NOT_YET_PRINTED,
    VerbatimScanPayload,
    VerbatimScanShown,
    build_verbatim_scan,
    scan_payload,
)
from chitragupta.core.review.verbatim_check._scan_render import render_scan_markdown
from chitragupta.core.review.verbatim_check._shared import _line_at, _newline_offsets, finding_id
