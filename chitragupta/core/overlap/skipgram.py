"""Tier 2: deterministic light-paraphrase detection via stemmed skip-grams
(docs/PLAGIARISM-DESIGN.md). Advisory only.

The word stream is split into even and odd original positions before stemming and stopword
filtering: splitting after would shift every later word's family when a paraphrase swaps a stopword
for a content word. Positions are original word indices, comparable with tier 1's.
Caches are separate files with their own version constants, so a stemmer change never rebuilds tier
1.
"""

from __future__ import annotations

import unicodedata
from bisect import bisect_right
from itertools import accumulate

from chitragupta.core.overlap import _pages_from_parsed_text, _norm, gram_hashes
from chitragupta.core.overlap._corpus_index import CorpusIndex, merged_index
from chitragupta.core.overlap._tier_files import DocFingerprint, Tier, _fingerprint_key, fingerprint
from chitragupta.core.overlap.porter_stemmer import stem

# Counted in content words: 5 stems span about tier 1's 8 raw words.
DEFAULT_N = 5

# Bump when the stemmer, stopwords, family split or `_norm` change; it is the whole cache migration.
_TOKENIZER_VERSION = f"4-unicode-{unicodedata.unidata_version}"

# A window counts only if fewer than this share of its stems are bare numbers: numeric tables match
# by chance. A window rule, not a token rule: `WORD` splits "48.2" in two, and dropping numbers
# would lose genuine shared figures.
MAX_NUMERIC_SHARE = 0.5

# Conservative: a leaked stopword only widens a window, while a wrongly listed content word costs
# recall.
STOPWORDS = frozenset(
    """
a an the and or but if then else when while as of to in on at by for
with about against between into through during before after above below
from up down out off over under again further once here there all any
both each few more most other some such no nor not only own same so
than too very s t can will just don should now is am are was were be
been being have has had having do does did doing would could might
must shall this that these those it its it's he she they we you i him
her them us our your their his ours yours theirs myself yourself
himself herself itself ourselves yourselves themselves what which who
whom
""".split()
)


def stem_filter(words: list[str]) -> tuple[list[str], list[int]]:
    """The stemmed content words, plus each one's index in `words`. Whole-stream, not family-split:
    for normalizing allowlisted phrases, never for generating skip-grams.
    """
    stems: list[str] = []
    positions: list[int] = []
    for i, w in enumerate(words):
        if w in STOPWORDS:
            continue
        stems.append(stem(w) if not w.isdigit() else w)
        positions.append(i)
    return stems, positions


def _families(words: list[str]) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    return (
        [(w, i) for i, w in enumerate(words) if i % 2 == 0],
        [(w, i) for i, w in enumerate(words) if i % 2 == 1],
    )


def _stem_filter_family(pairs: list[tuple[str, int]]) -> tuple[list[str], list[int]]:
    stems: list[str] = []
    positions: list[int] = []
    for w, i in pairs:
        if w in STOPWORDS:
            continue
        stems.append(stem(w) if not w.isdigit() else w)
        positions.append(i)
    return stems, positions


def skipgram_postings(words: list[str], n: int) -> list[tuple[int, int, int]]:
    """`(gram_hash, start, end)`; `start`/`end` are original indices, end-exclusive, matching tier
    1's convention. Even family first, not globally sorted. Corpus and draft both go through here,
    so the numeric rule is symmetric.
    """
    postings = []
    for pairs in _families(words):
        stems, positions = _stem_filter_family(pairs)
        # A running count, so each window's share is a subtraction.
        numeric = list(accumulate((s.isdigit() for s in stems), initial=0))
        for j, gh in enumerate(gram_hashes(stems, n)):
            if numeric[j + n] - numeric[j] >= n * MAX_NUMERIC_SHARE:
                continue
            postings.append((gh, positions[j], positions[j + n - 1] + 1))
    return postings


def _build_fingerprint(citekey: str, pdf_hash: str, parsed_path: str, n: int) -> DocFingerprint:
    page_words = [_norm(page_text) for page_text in _pages_from_parsed_text(parsed_path)]
    boundaries = list(accumulate(len(words) for words in page_words))
    words = [w for page in page_words for w in page]

    postings: list[tuple[int, int, int]] = []
    num_pages = len(boundaries)
    for gh, position, _end in skipgram_postings(words, n):
        # A bisect, not tier 1's sweep: even postings precede odd ones, so `position` is not
        # monotonic.
        page_idx = bisect_right(boundaries, position)
        postings.append((gh, min(page_idx, max(num_pages - 1, 0)) + 1, position))
    return DocFingerprint(
        citekey=citekey, key=_fingerprint_key(pdf_hash, parsed_path), n=n, postings=postings
    )


TIER = Tier(
    doc_suffix=".skipgram.fpr",
    index_stem="skipgram_index",
    tokenizer_version=_TOKENIZER_VERSION,
    header_version=1,
    build=_build_fingerprint,
)


def fingerprint_document(
    citekey: str, pdf_hash: str, parsed_path: str, n: int = DEFAULT_N
) -> DocFingerprint:
    return fingerprint(TIER, citekey, pdf_hash, parsed_path, n)


def build_corpus_index(n: int = DEFAULT_N) -> CorpusIndex:
    return merged_index(TIER, n)
