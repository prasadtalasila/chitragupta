"""Corpus-wide n-gram fingerprint index, cached under content/overlap/.

Code outside the package imports from here or from a module with no underscore.

Fingerprints are keyed by `(pdf_hash, parsed size, mtime_ns)`, not `pdf_hash` alone: `sync
--reparse` rewrites the text, not the PDF. Token positions are global, since a per-page reset breaks
runs across page breaks.
No writer lock: this must work during a `sync`, and the keys handle staleness. Gram hashes use
`blake2b`, stable across processes unlike `hash()`. Tokenization duplicates `verbatim_check`'s on
purpose: this layer does not import upward.
"""

from __future__ import annotations

# pylint: disable=unused-import
from chitragupta.core.overlap._corpus_index import (
    CorpusIndex,
    _checked_corpus_index_header,
    _corpus_key,
    _index_bin_path,
    _index_header_path,
    _load_corpus_index,
    _parse_corpus_index_binary,
    _save_corpus_index,
    _unpack_index_arrays,
    build_corpus_index,
    merged_index,
)
from chitragupta.core.overlap.doc_index import (
    _BASE,
    _MASK64,
    _TOKENIZER_VERSION,
    DEFAULT_N,
    WORD,
    _build_fingerprint,
    _norm,
    _pages_from_parsed_text,
    _word_hash,
    fingerprint_document,
    gram_hashes,
    grams_for_citekey,
    words,
)
from chitragupta.core.overlap.ledger_items import _ledger_connect_ro, _ledger_items, ledger_item
from chitragupta.core.overlap._tier_files import (
    DocFingerprint,
    Tier,
    _atomic_write_bytes,
    _atomic_write_json,
    _doc_cache_path,
    _fingerprint_key,
    _load_doc_cache,
    _parse_cached_postings,
    _save_doc_cache,
)
from chitragupta.core.overlap._query import pages_for_gram, postings_for_gram

# pylint: enable=unused-import
