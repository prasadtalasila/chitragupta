"""Per-document n-gram fingerprinting and its on-disk cache, with no ledger or corpus awareness.
Tier 2 and `core/draft/dossier/_evidence_check.py` import private helpers from here.
"""

import functools
import hashlib
import json
import os
import re
import unicodedata
import uuid
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.citekey_safety import citekey_path

DEFAULT_N = 8

# Chinese, Japanese, Thai, Lao, Khmer and Myanmar: no spaces between words, so a run of them is no
# word. Left unread, and reported as such by the scan.
_UNSPACED = (
    "\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u2e80-\u2fdf\u3005-\u3007\u3021-\u3029"
    "\u3038-\u303c\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
    "\uff66-\uff9f\U00020000-\U0003ffff"
)
NOT_READ = re.compile(f"[{_UNSPACED}]")
# Every combining mark is in these planes; a test holds the class to it.
MARK_PLANES = (0, 1, 14)
# Conjoining Hangul vowels and finals: NFKC joins them to the syllable before, as it does a mark.
_JAMO = "\u1160-\u11ff\ud7b0-\ud7ff"


def _ranges(codes) -> str:
    out, start, last = [], None, None
    for code in codes:
        if start is not None and code == last + 1:
            last = code
            continue
        if start is not None:
            out.append(f"{re.escape(chr(start))}-{re.escape(chr(last))}")
        start = last = code
    out.append(f"{re.escape(chr(start))}-{re.escape(chr(last))}")
    return "".join(out)


@functools.cache
def _patterns() -> tuple[re.Pattern, re.Pattern]:
    """`(word, cluster)`, built on first use: the mark class walks three Unicode planes, a cost a
    command that never reads a word must not pay at import.
    """
    marks = _ranges(
        code
        for plane in MARK_PLANES
        for code in range(plane << 16, (plane + 1) << 16)
        if unicodedata.category(chr(code))[0] == "M"
    )
    # A letter or digit, then letters, digits and the marks on them: `\w` alone cuts an Indic word
    # at every vowel sign, and `_` stays a separator so `snake_case` is two words, as in ASCII.
    word = re.compile(f"[^\\W_{_UNSPACED}](?:[^\\W_{_UNSPACED}]|[{marks}])*")
    return word, re.compile(f".[{marks}{_JAMO}]*", re.DOTALL)


class _Word:
    """`WORD` for its importers, the pattern itself built on first use."""

    def __getattr__(self, name: str) -> object:
        return getattr(_patterns()[0], name)


WORD = _Word()


def fold(text: str) -> str:
    """NFKC then casefold: a ligature, a math-italic letter or an accent reads as its plain letters
    on both sides. ASCII text only lowercases.
    """
    if text.isascii():
        return text.lower()
    return unicodedata.normalize("NFKC", text).casefold()


def fold_offsets(text: str) -> tuple[str, list[int] | None]:
    """`fold(text)` and each of its characters' index in `text`, None when they coincide. Folded
    one base character and its marks at a time, which gives `fold`'s own result.
    """
    if text.isascii():
        return text.lower(), None
    parts, offsets = [], []
    for cluster in _patterns()[1].finditer(text):
        folded = fold(cluster.group())
        parts.append(folded)
        offsets.extend([cluster.start()] * len(folded))
    return "".join(parts), offsets


def words(text: str) -> list[str]:
    return WORD.findall(fold(text))


def cluster_end(text: str, index: int) -> int:
    """Where the base character at `index` and the marks on it end."""
    return _patterns()[1].match(text, index).end()


def word_spans(text: str) -> list[tuple[int, int, str]]:
    """`(start, end, word)` with `text[start:end]` the word as written."""
    folded, offsets = fold_offsets(text)
    if offsets is None:
        return [(m.start(), m.end(), m.group()) for m in WORD.finditer(folded)]
    return [
        (offsets[m.start()], cluster_end(text, offsets[m.end() - 1]), m.group())
        for m in WORD.finditer(folded)
    ]


_norm = words


# Bump on any tokenizer change; both cache loaders gate on it, so the bump is the whole migration.
# The Unicode tables decide what `\w`, NFKC and the marks are, so a Python with others rebuilds.
_TOKENIZER_VERSION = f"3-unicode-{unicodedata.unidata_version}"

# A large odd multiplier (Fibonacci hashing).
_BASE = 0x9E3779B97F4A7C15
_MASK64 = (1 << 64) - 1


def _word_hash(word: str) -> int:
    return int.from_bytes(hashlib.blake2b(word.encode("utf-8"), digest_size=8).digest(), "big")


def gram_hashes(words: list[str], n: int) -> list[int]:
    """`gram_hashes(words, n)[j]` hashes `words[j:j + n]`. `n < 1` raises: `n == 0` would hash every
    window to one constant and match every draft position.
    """
    if n < 1:
        raise ValueError(f"n must be >= 1, got {n}")
    if len(words) < n:
        return []
    word_hashes = [_word_hash(w) for w in words]
    base_pow = pow(_BASE, n - 1, 1 << 64)
    h = 0
    for i in range(n):
        h = (h * _BASE + word_hashes[i]) & _MASK64
    hashes = [h]
    for j in range(1, len(words) - n + 1):
        h = ((h - word_hashes[j - 1] * base_pow) * _BASE + word_hashes[j + n - 1]) & _MASK64
        hashes.append(h)
    return hashes


def _pages_from_parsed_text(parsed_path: str) -> list[str]:
    raw = Path(parsed_path).read_text(encoding="utf-8", errors="replace")
    return re.sub(r"[\x00-\x08\x0e-\x1f]", " ", raw).split("\f")


def _fingerprint_key(pdf_hash: str, parsed_path: str) -> list:
    try:
        st = Path(parsed_path).stat()
    except OSError:
        return [pdf_hash, None, None]
    return [pdf_hash, st.st_size, st.st_mtime_ns]


@dataclass
class DocFingerprint:
    citekey: str
    key: list
    n: int
    # In position (and so page) order.
    postings: list[tuple[int, int, int]]


def _doc_cache_path(citekey: str) -> Path:
    return citekey_path(config.OVERLAP_DIR / "docs", citekey, ".fpr")


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Unique temp name, then os.replace.
    tmp_path = path.with_name(f"{path.name}.tmp-{os.getpid()}-{uuid.uuid4().hex}")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    os.replace(tmp_path, path)


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.tmp-{os.getpid()}-{uuid.uuid4().hex}")
    with open(tmp_path, "wb") as f:
        f.write(data)
    os.replace(tmp_path, path)


def _parse_cached_postings(
    data: object, key: list, n: int, tokenizer_version: int
) -> "list[tuple[int, int, int]] | None":
    """Shared with tier 2; `tokenizer_version` is passed in so each tier's invalidation stays
    independent. `None` for any cache miss.
    """
    if not isinstance(data, dict):
        return None
    if data.get("tokenizer_version") != tokenizer_version or data.get("n") != n:
        return None
    if data.get("key") != key:
        return None
    postings = data.get("postings")
    if not isinstance(postings, list):
        return None
    try:
        return [(int(h), int(p), int(pos)) for h, p, pos in postings]
    except (TypeError, ValueError):
        return None


def _load_doc_cache(citekey: str, key: list, n: int) -> "DocFingerprint | None":
    """`None` for any cache miss, never raising."""
    try:
        with open(_doc_cache_path(citekey), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
    parsed_postings = _parse_cached_postings(data, key, n, _TOKENIZER_VERSION)
    if parsed_postings is None:
        return None
    return DocFingerprint(citekey=citekey, key=key, n=n, postings=parsed_postings)


def _save_doc_cache(fp: DocFingerprint) -> None:
    payload = {
        "tokenizer_version": _TOKENIZER_VERSION,
        "n": fp.n,
        "key": fp.key,
        "postings": [list(p) for p in fp.postings],
    }
    _atomic_write_json(_doc_cache_path(fp.citekey), payload)


def _build_fingerprint(citekey: str, pdf_hash: str, parsed_path: str, n: int) -> DocFingerprint:
    """One word stream, not page by page, so a gram straddling a page break exists. `position` is
    global; `page` is that of the gram's first word.
    """
    page_words = [_norm(page_text) for page_text in _pages_from_parsed_text(parsed_path)]
    boundaries = list(accumulate(len(words) for words in page_words))
    words = [w for page in page_words for w in page]
    postings: list[tuple[int, int, int]] = []
    # Positions ascend, so `page_idx` only advances.
    page_idx = 0
    num_pages = len(boundaries)
    for position, gram_hash in enumerate(gram_hashes(words, n)):
        while page_idx < num_pages and position >= boundaries[page_idx]:
            page_idx += 1
        postings.append((gram_hash, page_idx + 1, position))
    return DocFingerprint(
        citekey=citekey, key=_fingerprint_key(pdf_hash, parsed_path), n=n, postings=postings
    )


def fingerprint_document(
    citekey: str, pdf_hash: str, parsed_path: str, n: int = DEFAULT_N
) -> DocFingerprint:
    key = _fingerprint_key(pdf_hash, parsed_path)
    cached = _load_doc_cache(citekey, key, n)
    if cached is not None:
        return cached
    fp = _build_fingerprint(citekey, pdf_hash, parsed_path, n)
    _save_doc_cache(fp)
    return fp


def grams_for_citekey(
    citekey: str, pdf_hash: str, parsed_path: str, n: int = DEFAULT_N
) -> dict[int, int]:
    """The page is the lowest the gram occurs on."""
    fp = fingerprint_document(citekey, pdf_hash, parsed_path, n)
    pages: dict[int, int] = {}
    for gram_hash, page, _position in fp.postings:
        if gram_hash not in pages or page < pages[gram_hash]:
            pages[gram_hash] = page
    return pages
