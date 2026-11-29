"""Plagiarism / page-locator helper for reviewing a draft.

A review aid, never a gate, no write lock; chitragupta/core/review/__init__.py
owns where a written report goes. Reached only through
chitragupta/cli/review/__init__.py: this package has no __main__ block, so
`python -m chitragupta.core.review.verbatim_check` would exit 0 doing nothing
(docs/ARCHITECTURE.md: command surfaces stay one level deep).

Four modes:
    python -m chitragupta.review verbatim overlap <draft.md> <citekey> [--n 8]
        longest verbatim word-n-gram runs shared with one cited source.

    python -m chitragupta.review verbatim scan <draft.md> [--min-run 8] [--gap 1]
                                       [--limit N] [--json]
                                       [--write] [--formats md,tex,pdf]
        the whole draft against the whole corpus index
        (chitragupta/core/overlap_index.py), catching reuse from uncited
        sources and in uncited prose. --write files the report (and its
        `.json` sibling, see `scan_payload`) under content/review/.

    python -m chitragupta.review verbatim recheck <draft.md> --baseline <scan.json>
                                          [--json]
        re-scan at the baseline's floor and report findings gone, kept and
        introduced: #129's acceptance test, decided deterministically
        rather than by a model comparing reports. Still exits 0.

    python -m chitragupta.review verbatim locate <citekey> "<phrase>" [more phrases...]
        which PDF page each phrase (or its distinctive words) is on.

Exits 0 findings or not; 1 for a draft the layer will not read; 2 for a
malformed invocation. A package since #361; every name is re-exported
so `vc.<name>` still reaches it. The modes' parsers and printing are
chitragupta/cli/review/verbatim.py's.
"""

from chitragupta.core.review.verbatim_check._allowlist import (
    _load_allowlist_phrases,
    _mask_allowlisted,
    _mask_allowlisted_stemmed,
)
from chitragupta.core.review.verbatim_check._baseline import _BASELINE_FIELDS, load_baseline
from chitragupta.core.review.verbatim_check._corpus import norm, pages, pdf_path, sentences_citing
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
    recheck_command,
    recheck_findings,
    recheck_payload,
)
from chitragupta.core.review.verbatim_check._scan import (
    LONG_RUN_WORDS,
    _PAYLOAD_FIELDS,
    _bucket,
    _bucket_title,
    published,
    scan_findings,
)
from chitragupta.core.review.verbatim_check._scan_notes import _flags, _tier_note
from chitragupta.core.review.verbatim_check._scan_cmd import (
    NOT_YET_PRINTED,
    VerbatimScanPayload,
    VerbatimScanShown,
    build_verbatim_scan,
    scan_command,
    scan_payload,
)
from chitragupta.core.review.verbatim_check._scan_render import render_scan_markdown
from chitragupta.core.review.verbatim_check._shared import _line_at, _newline_offsets, finding_id
