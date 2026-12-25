"""Corpus-wide n-gram fingerprint index, cached under content/overlap/. The one import site callers
and tests use.

Fingerprints are keyed by `(pdf_hash, parsed size, mtime_ns)`, not `pdf_hash` alone: `sync
--reparse` rewrites the text, not the PDF. Token positions are global, since a per-page reset breaks
runs across page breaks.
No writer lock: this must work during a `sync`, and the keys handle staleness. Gram hashes use
`blake2b`, stable across processes unlike `hash()`. Tokenization duplicates `verbatim_check`'s on
purpose: this layer does not import upward.
"""

from __future__ import annotations

# pylint: disable=unused-import
from chitragupta.core.overlap_index_corpus import (  # noqa: F401
    _HEADER_VERSION,
    CorpusIndex,
    _checked_corpus_index_header,
    _corpus_key,
    _index_bin_path,
    _index_header_path,
    _load_corpus_index,
    _merge_corpus_index,
    _parse_corpus_index_binary,
    _save_corpus_index,
    _unpack_index_arrays,
    build_corpus_index,
)
from chitragupta.core.overlap_index_doc import (  # noqa: F401
    _BASE,
    _MASK64,
    _TOKENIZER_VERSION,
    DEFAULT_N,
    WORD,
    DocFingerprint,
    _atomic_write_bytes,
    _atomic_write_json,
    _build_fingerprint,
    _doc_cache_path,
    _fingerprint_key,
    _load_doc_cache,
    _norm,
    _pages_from_parsed_text,
    _parse_cached_postings,
    _save_doc_cache,
    _word_hash,
    fingerprint_document,
    gram_hashes,
    grams_for_citekey,
    words,
)
from chitragupta.core.overlap_index_ledger import (  # noqa: F401
    _ledger_connect_ro,
    _ledger_items,
    ledger_item,
)
from chitragupta.core.overlap_index_query import (  # noqa: F401
    pages_for_gram,
    postings_for_gram,
)

# pylint: enable=unused-import
