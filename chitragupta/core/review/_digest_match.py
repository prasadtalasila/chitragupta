"""Is each run of a verbatim digest really in the source it cites, and
what is every sentence that is not? (#991)

**The run is the unit; the sentence is the diagnosis.** A run
`_quotation_match.locate` finds whole raises nothing. Otherwise it splits
into sentences: one found alone is copied; one mostly on one page is a
`copy-mismatch`; anything else is `unquoted-text`, plus `unsupported-text`
when uncited or below `PROVENANCE_WEAK_SCORE` by provenance's
`score_claim`.

A run of the drafter's own words (`Run.own`: `[see @key]`, an `own:`
marker, a table row) is checked for support, not copying (#1172), and
never raises `unquoted-text`.

The headline is the unsupported fraction, words of sentences carrying a
`FRACTION_CLASSES` finding over all words. `words_copied + words_own +
words_flagged + words_unverifiable == words_total`, because `check_run`
routes every sentence to exactly one list. `dangling-reference` and
`repeated-text` count in none: they fault where a copy stops, not support.

`MISMATCH_SHARE` is not tuned (R3): it is `near_miss`'s share, and no
corpus has been measured against it.

A run citing any source without reading-ordered passages is
`unverifiable`: never `absent` (as `quotation.py`), and never matched
against the other sources alone, which would call copied text own words.
Records live in `_digest_model.py` and are re-exported here.
"""

from collections.abc import Callable

from chitragupta.core import config
from chitragupta.core.draft.passages import Passage, distinctive
from chitragupta.core.review import _quotation_match
from chitragupta.core.review._digest_dangling import dangling
from chitragupta.core.review._digest_model import (
    CLASSES,
    FRACTION_CLASSES,
    Checked,
    Finding,
    Own,
    Span,
    Unverifiable,
)
from chitragupta.core.review._digest_runs import Run
from chitragupta.core.review.citation_provenance import score_claim

# At least this share of an unfound sentence's distinctive words on one
# page makes it a drifted copy rather than own words.
MISMATCH_SHARE = 0.8

_NO_READING_ORDER = (
    "no reading-ordered passages -- run `chitragupta enrich --stages docling` "
    "so the source has a Docling sidecar to match against"
)

__all__ = [
    "CLASSES",
    "FRACTION_CLASSES",
    "MISMATCH_SHARE",
    "Checked",
    "Finding",
    "Own",
    "Span",
    "Unverifiable",
    "check_run",
    "page_note",
]

Lookup = Callable[[str], tuple[list[Passage], str | None]]


def page_note(cited: tuple[int, int] | None, pages: list[int] | tuple[int, ...]) -> str | None:
    """`cited p. A-B, found on p. X` when no found page is in the hint's
    range; None when there is no hint, no page, or agreement."""
    if cited is None or not pages:
        return None
    first, last = cited
    if any(first <= page <= last for page in pages):
        return None
    hint = f"p. {first}" if first == last else f"p. {first}-{last}"
    return f"cited {hint}, found on p. {', '.join(str(page) for page in pages)}"


def _span(run: Run, line: int, text: str, tier: str, pages, extra: str | None = None) -> Span:
    notes = [note for note in (page_note(run.cited, pages), extra) if note]
    return Span(line, run.citekeys, text, tier, tuple(pages), run.cited, "; ".join(notes) or None)


def _unsupported(run: Run, at: tuple[int, int], sentence: str, passages) -> Finding | None:
    """`unsupported-text` when nothing cites the sentence or its cited
    sources do not lexically support it; `at` is `(line, seq)`."""
    score, passage = score_claim(sentence, passages) if run.citekeys else (0.0, None)
    if score >= config.PROVENANCE_WEAK_SCORE:
        return None
    detail = {"support_score": round(score, 3), "page": passage.page if passage else None}
    return Finding("unsupported-text", at[0], sentence, run.citekeys, detail, at[1])


def _own(run: Run, at: tuple[int, int], sentence: str, passages: list[Passage]) -> list[Finding]:
    unsupported = _unsupported(run, at, sentence, passages)
    unquoted = Finding("unquoted-text", at[0], sentence, run.citekeys, {}, at[1])
    return [unquoted] + ([unsupported] if unsupported else [])


def _mismatch(
    run: Run, at: tuple[int, int], sentence: str, quotable: list[Passage]
) -> Finding | None:
    """A `copy-mismatch` finding, or None when the sentence is not mostly
    on any one page."""
    share, page = _quotation_match.near_miss(sentence, quotable)
    if share < MISMATCH_SHARE:
        return None
    on_page: set[str] = set().union(*(p.words for p in quotable if p.page == page))
    detail = {
        "page": page,
        "share": round(share, 3),
        "missing": sorted(distinctive(sentence) - on_page),
    }
    return Finding("copy-mismatch", at[0], sentence, run.citekeys, detail, at[1])


def _assembled(run: Run, spans: list[Span]) -> Span:
    """Every sentence found, just not contiguously: one copied span, with
    where it came from. Information, not a finding."""
    pages = sorted({page for span in spans for page in span.pages})
    places = len({span.pages for span in spans})
    where = ", ".join(str(page) for page in pages) or "?"
    note = f"assembled from {places} places" if places > 1 else f"assembled within p. {where}"
    return _span(run, run.line, run.text, "assembled", pages, note)


def _sentences(run: Run, checked: Checked) -> list[tuple[tuple[int, int], str]]:
    """`((line, seq), sentence)` per sentence of `run`, numbering them on
    from the sentences `checked` has already seen."""
    base = checked.sentences
    checked.sentences += len(run.sentences)
    return [
        ((line, base + index), sentence)
        for index, (line, sentence) in enumerate(zip(run.lines, run.sentences, strict=True))
    ]


def _sentence_level(
    run: Run, quotable: list[Passage], passages: list[Passage], checked: Checked
) -> None:
    spans, findings = [], []
    for at, sentence in _sentences(run, checked):
        located = _quotation_match.locate(sentence, quotable)
        if located is not None:
            spans.append(_span(run, at[0], sentence, *located))
            continue
        mismatch = _mismatch(run, at, sentence, quotable)
        findings.extend([mismatch] if mismatch else _own(run, at, sentence, passages))
    if not findings and len(spans) > 1:
        spans = [_assembled(run, spans)]
    checked.spans.extend(spans)
    checked.findings.extend(findings)


def _sources(run: Run, lookup: Lookup) -> tuple[list[Passage], list[Passage], list[str]]:
    """Every passage the run's citekeys reach, the quotable ones, and one
    reason per citekey that has none."""
    passages, quotable, reasons = [], [], []
    for citekey in run.citekeys:
        found, reason = lookup(citekey)
        readable = [p for p in found if p.quotable]
        passages.extend(found)
        quotable.extend(readable)
        if not readable:
            reasons.append(f"{citekey}: {reason or _NO_READING_ORDER}")
    return passages, quotable, reasons


def _check_own(run: Run, lookup: Lookup, checked: Checked) -> None:
    if not run.citekeys:
        checked.own += [Own(line, (), s) for line, s in zip(run.lines, run.sentences, strict=True)]
        return
    passages, reasons = [], []
    for citekey in run.citekeys:
        found, reason = lookup(citekey)
        passages += found
        if not found:
            reasons.append(f"{citekey}: {reason or 'no passages'}")
    if reasons:
        checked.unverifiable.append(
            Unverifiable(run.line, run.citekeys, run.words, "; ".join(reasons))
        )
        return
    for at, sentence in _sentences(run, checked):
        unsupported = _unsupported(run, at, sentence, passages)
        if unsupported:
            checked.findings.append(unsupported)
        else:
            checked.own.append(Own(at[0], run.citekeys, sentence))


def check_run(
    run: Run, lookup: Lookup, checked: Checked, shown: frozenset[tuple[str, str]] = frozenset()
) -> None:
    """Verify one run and record the outcome on `checked`. `shown` is
    `_digest_runs.shown_figures` of the whole digest."""
    checked.words_total += run.words
    checked.findings += [
        Finding("dangling-reference", line, sentence, run.citekeys, detail)
        for line, sentence, detail in dangling(run, shown)
    ]
    if run.own:
        _check_own(run, lookup, checked)
        return
    if not run.citekeys:
        for at, sentence in _sentences(run, checked):
            checked.findings.extend(_own(run, at, sentence, []))
        return
    passages, quotable, reasons = _sources(run, lookup)
    if reasons:
        checked.unverifiable.append(
            Unverifiable(run.line, run.citekeys, run.words, "; ".join(reasons))
        )
        return
    located = _quotation_match.locate(run.text, quotable)
    if located is not None:
        checked.spans.append(_span(run, run.line, run.text, *located))
        return
    _sentence_level(run, quotable, passages, checked)
