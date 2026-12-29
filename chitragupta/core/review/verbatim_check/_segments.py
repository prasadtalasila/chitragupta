"""What a *sentence* is on each side of the embedding tier's alignment. A sentence is usable only if
it can say where it came from: a draft sentence its word range, a source sentence its page.
Page-level `pdftotext` passages are dropped: column-spliced text would yield a confident finding
about text nobody wrote. Stdlib only.
"""

import bisect
import operator
import re
from collections.abc import Sequence
from dataclasses import dataclass

from chitragupta.core.draft import dossier
from chitragupta.core import sentences
from chitragupta.core.markup.structure import HASH_LINE, TEX_LINE
from chitragupta.core.corpus import passages


# A segment longer than this is cut into overlapping windows, `WINDOW_STRIDE` apart. Load-bearing:
# in a single-field corpus the topic dominates a whole sentence's vector
# (docs/PLAGIARISM-DESIGN.md). Half-window stride, so any clause this long falls whole in some
# window.
WINDOW_WORDS = 20
WINDOW_STRIDE = 10


@dataclass(frozen=True)
class DraftSentence:
    """`[word_start, word_end)` is a range of `verbatim_check._tokenize_draft`'s word stream."""

    text: str
    word_start: int
    word_end: int


@dataclass(frozen=True)
class DraftSection:
    title: str
    citekeys: list[str]
    sentences: list[DraftSentence]


def matched_words(section: DraftSection, matched: tuple[int, ...]) -> int:
    """A union, not a sum, since windows overlap."""
    covered: set[int] = set()
    for index in matched:
        segment = section.sentences[index]
        covered |= set(range(segment.word_start, segment.word_end))
    return len(covered)


# Dropped, not blanked as `verbatim_check` does: offsets live in `word_start`/`word_end`, and a
# marker is not prose.
_CITE_MARKER = re.compile(r"\[@[^\]]+\]|\\cite[tp]?\{[^}]*\}")


def _sentence_text(raw: str) -> str:
    return re.sub(r"\s{2,}", " ", _CITE_MARKER.sub(" ", raw)).strip()


# Words' first characters ascend, so two binary searches suffice, via `key=` rather than a per-call
# list.
_FIRST_CHAR = operator.itemgetter(0)


def _word_range(word_spans: list[tuple[int, int]], start: int, end: int) -> tuple[int, int]:
    """Half-open."""
    return (
        bisect.bisect_left(word_spans, start, key=_FIRST_CHAR),
        bisect.bisect_left(word_spans, end, key=_FIRST_CHAR),
    )


def draft_sections(
    text: str,
    word_spans: list[tuple[int, int]],
    citekeys_by_section: dict[str, list[str]],
    *,
    latex: bool = False,
) -> tuple[list[DraftSection], int]:
    """Also returns how many of the dossier's recorded sections match no heading of the draft
    (#499), which tells a renamed heading apart from a thin one. A section with no recorded citekeys
    is dropped, never scanned against the whole corpus.
    """
    line_starts = _line_starts(text)
    draft_headings = dossier.sections(text, latex=latex)
    draft_titles = {heading.title for heading in draft_headings}
    # Only a title with real citekeys counts as unmatched; an empty list is legitimately thin.
    unmatched = sum(
        1 for title, keys in citekeys_by_section.items() if keys and title not in draft_titles
    )
    found = []
    for section in draft_headings:
        citekeys = citekeys_by_section.get(section.title) or []
        if not citekeys:
            continue
        # The heading is excluded: a label, and nearly pure topic. Both ends clamped: a final-line
        # heading with no newline would raise IndexError.
        start = line_starts[section.start] if section.start < len(line_starts) else len(text)
        end = line_starts[section.end] if section.end < len(line_starts) else len(text)
        section_sentences = _sentences_in(text, word_spans, start, end)
        if section_sentences:
            found.append(DraftSection(section.title, list(citekeys), section_sentences))
    return found, unmatched


def _line_starts(text: str) -> list[int]:
    starts = [0]
    for m in re.finditer("\n", text):
        starts.append(m.end())
    return starts


# These lines carry no `.!?`, so without this a paragraph welds onto the list below it.
# Deliberately not `_blocks._OPENS_BLOCK`, whose callers must keep blockquotes whole as claims.
_BLOCK_OPENER = re.compile(
    r"^[ \t]*(?:"
    r"[-*+][ \t]|\d+[.)][ \t]|\||>|\\item\b|\\(?:begin|end)\{"
    rf")|^{HASH_LINE}|^{TEX_LINE}",
    re.MULTILINE,
)


def _blocks(text: str) -> list[tuple[int, int]]:
    """Sentences never cross two blocks."""
    cuts = {0, len(text)}
    for m in re.finditer(r"\n[ \t]*\n", text):
        cuts |= {m.start(), m.end()}
    for m in _BLOCK_OPENER.finditer(text):
        cuts.add(m.start())
    ordered = sorted(cuts)
    return list(zip(ordered, ordered[1:]))


def _sentences_in(
    text: str, word_spans: list[tuple[int, int]], start: int, end: int
) -> list[DraftSentence]:
    """Drops any that covers no word of the draft word stream, which is how the regions
    `_tokenize_draft` masked stay out.
    """
    found = []
    section = text[start:end]
    for block_start, block_end in _blocks(section):
        for sentence_start, sentence_end in sentences.spans(section[block_start:block_end]):
            found += _one_sentence(
                text,
                word_spans,
                start + block_start + sentence_start,
                start + block_start + sentence_end,
            )
    return found


def _one_sentence(
    text: str, word_spans: list[tuple[int, int]], start: int, end: int
) -> list[DraftSentence]:
    """Cut in the word-index domain, not on whitespace: `roll-to-roll` is one whitespace token but
    three stream tokens, and offsets must match.
    """
    word_start, word_end = _word_range(word_spans, start, end)
    # No empty-body guard: a window spans whole words, and a citation marker can never be all of
    # one.
    return [
        DraftSentence(
            _sentence_text(text[word_spans[span_start][0] : word_spans[span_end - 1][1]]),
            span_start,
            span_end,
        )
        for span_start, span_end in _windows(word_start, word_end)
    ]


def _windows(start: int, end: int) -> list[tuple[int, int]]:
    """Empty when the range is."""
    if end <= start:
        return []
    if end - start <= WINDOW_WORDS:
        return [(start, end)]
    cuts = range(start, end - WINDOW_WORDS + 1, WINDOW_STRIDE)
    windows = [(cut, cut + WINDOW_WORDS) for cut in cuts]
    # A final window ending at `end` covers the tail the stride missed.
    if windows[-1][1] < end:
        windows.append((end - WINDOW_WORDS, end))
    return windows


@dataclass(frozen=True)
class SourceSentence:
    text: str
    page: int
    sentence: int = 0
    first_word: int = 0


def joined(span: Sequence[SourceSentence]) -> str:
    """Each word once: windows of one sentence overlap by half."""
    out: list[str] = []
    taken = 0
    previous = None
    for window in span:
        words = window.text.split()
        if previous is None or window.sentence != previous:
            out.extend(words)
        else:
            out.extend(words[taken - window.first_word :])
        taken = window.first_word + len(words)
        previous = window.sentence
    return " ".join(out)


def _source_windows(text: str) -> list[tuple[int, str]]:
    """Split on whitespace, since a finding needs only the passage's page."""
    words = text.split()
    if len(words) <= WINDOW_WORDS:
        return [(0, text)] if text else []
    cuts = range(0, len(words) - WINDOW_WORDS + 1, WINDOW_STRIDE)
    windows = [(cut, " ".join(words[cut : cut + WINDOW_WORDS])) for cut in cuts]
    if len(words) % WINDOW_STRIDE:
        windows.append((len(words) - WINDOW_WORDS, " ".join(words[-WINDOW_WORDS:])))
    return windows


def source_sentences(con, citekey: str) -> list[SourceSentence]:
    """Only quotable, paged passages; see the module docstring."""
    found, _reason = passages.source_passages(con, citekey)
    out = []
    number = 0
    for passage in found:
        if passage.text is None or passage.page is None:
            continue
        for start, end in sentences.spans(passage.text):
            for first, body in _source_windows(passage.text[start:end].strip()):
                out.append(SourceSentence(body, passage.page, number, first))
            number += 1
    return out
