"""The two quick tiers (exact, skip-gram) on their own, and the filed
embedding findings still true of a draft after an edit.
"""

from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import overlap_index
from chitragupta.core.draft import citation_gate, style_exceptions
from chitragupta.core.review.verbatim_check._allowlist import (
    _load_allowlist_phrases,
    _mask_allowlisted,
)
from chitragupta.core.review.verbatim_check._citekeys import _known_citekeys
from chitragupta.core.review.verbatim_check._corpus import norm
from chitragupta.core.review.verbatim_check._exact import _exact_tier_findings
from chitragupta.core.review.verbatim_check._lexical_reach import LEXICAL_TIERS
from chitragupta.core.review.verbatim_check._lexical_reach import not_run as reach_not_run
from chitragupta.core.review.verbatim_check._masking import _DraftWord, _tokenize_draft
from chitragupta.core.review.verbatim_check._names import names_heavy
from chitragupta.core.review.verbatim_check._shared import (
    _line_at,
    _newline_offsets,
    _run_is_quoted,
)
from chitragupta.core.review.verbatim_check._skipgram import _skipgram_tier_findings


@dataclass
class Scanned:
    findings: list[dict]
    suppressed: int
    words: list[_DraftWord]
    word_strs: list[str]
    paragraph_citekeys: list[set[str]]
    newlines: list[int]
    text: str
    allowlist: list[tuple[str, ...]]
    min_run: int
    # What these two tiers could not read (`_lexical_reach`), in `tiers_not_run`'s shape.
    not_run: list[dict]


def _not_contained(skipgram: list[dict], exact: list[dict]) -> list[dict]:
    """Containment, not overlap: mere overlap must not hide a verbatim island inside a longer
    paraphrase.
    """
    return [
        f
        for f in skipgram
        if not any(
            e["citekey"] == f["citekey"]
            and e["start"] <= f["start"]
            and f["start"] + f["span_words"] <= e["start"] + e["span_words"]
            for e in exact
        )
    ]


def scan(draft: Path, min_run: int | None, gap: int, text: str | None = None) -> Scanned:
    """Raises `ValueError` as `scan_findings` documents."""
    if min_run is None:
        min_run = overlap_index.DEFAULT_N
    if text is None:
        text = Path(draft).read_text(encoding="utf-8")
    words, paragraph_citekeys = _tokenize_draft(
        text, latex=citation_gate.is_latex(draft), citekeys=_known_citekeys()
    )
    word_strs = [w.text for w in words]
    newlines = _newline_offsets(text)
    # A run declared project terms account for cannot be repaired by rewording, so it is not
    # reported (#1187).
    terms = (tuple(norm(term)) for term in style_exceptions.terms())
    allowlist = _load_allowlist_phrases() + [t for t in terms if t]
    shared = (words, word_strs, paragraph_citekeys, newlines, text, min_run, gap, allowlist)
    exact, exact_suppressed = _exact_tier_findings(*shared)
    skipgram, skipgram_suppressed = _skipgram_tier_findings(*shared)
    findings = exact + _not_contained(skipgram, exact)
    for f in findings:
        f["names"] = names_heavy(f["draft_text"])
    return Scanned(
        findings,
        exact_suppressed + skipgram_suppressed,
        words,
        word_strs,
        paragraph_citekeys,
        newlines,
        text,
        allowlist,
        min_run,
        reach_not_run(text, bool(words)),
    )


def filed_int(filed: dict | None, key: str, fallback: int) -> int:
    value = (filed or {}).get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else fallback


def filed_not_run(filed: dict) -> list[dict]:
    """Older reports say no `partial`: they named only a tier that did not run at all. The lexical
    tiers' entries are left out: every scan that runs those tiers says afresh what they missed.
    """
    entries = [{"partial": False, **entry} for entry in filed.get("tiers_not_run") or []]
    return [entry for entry in entries if entry.get("tier") not in LEXICAL_TIERS]


def filed_changed(filed: dict | None) -> int:
    """The restatements earlier re-files dropped since the last full scan."""
    entries = filed_not_run(filed or {})
    return sum(filed_int(entry, "changed", 0) for entry in entries if entry.get("earlier"))


def filed_cap(filed: dict | None) -> int | None:
    """The `--limit` that may have cut restatements from the last full scan, which its re-files
    keep on their `earlier` entry. A scan with fewer findings than its limit was not cut.
    """
    for entry in filed_not_run(filed or {}):
        if entry.get("earlier"):
            return filed_int(entry, "capped", 0) or None
    limit = filed_int(filed, "limit", 0)
    findings = (filed or {}).get("findings")
    cut = isinstance(findings, list) and len(findings) >= limit
    return limit if limit and cut else None


def _occurrences(
    text: str, scanned: Scanned, firsts: dict[int, int], lasts: dict[int, int]
) -> list[int]:
    """Starting and ending on a word."""
    found = []
    at = scanned.text.find(text)
    while at != -1:
        if at in firsts and at + len(text) in lasts:
            found.append(at)
        at = scanned.text.find(text, at + 1)
    return found


def _assignment(starts: list[int], positions: list[int]) -> list[int | None]:
    """One distinct position, in order, for each filed start, or `None`: fewest dropped first, then
    the least total distance.
    """
    k, m = len(starts), len(positions)
    best = [[(i, 0)] + [(0, 0)] * m for i in range(k + 1)]
    best[0] = [(0, 0)] * (m + 1)
    for i in range(1, k + 1):
        for j in range(1, m + 1):
            gap = abs(starts[i - 1] - positions[j - 1])
            best[i][j] = min(
                best[i][j - 1],
                (best[i - 1][j][0] + 1, best[i - 1][j][1]),
                (best[i - 1][j - 1][0], best[i - 1][j - 1][1] + gap),
            )
    chosen: list[int | None] = [None] * k
    i, j = k, m
    while i and j:
        gap = abs(starts[i - 1] - positions[j - 1])
        if best[i][j] == best[i][j - 1]:
            j -= 1
        elif best[i][j] == (best[i - 1][j - 1][0], best[i - 1][j - 1][1] + gap):
            chosen[i - 1] = positions[j - 1]
            i, j = i - 1, j - 1
        else:
            i -= 1
    return chosen


def _places(
    olds: list[dict], scanned: Scanned, firsts: dict[int, int], lasts: dict[int, int]
) -> list[tuple[int, int, int] | None]:
    """`(first word, last word + 1, offset)`, or `None`. Findings sharing an id and words take
    distinct occurrences.
    """
    groups: dict[tuple[str, str], list[int]] = {}
    for n, old in enumerate(olds):
        groups.setdefault((old["id"], old["draft_text"]), []).append(n)
    places: list[tuple[int, int, int] | None] = [None] * len(olds)
    for (_, text), members in groups.items():
        members.sort(key=lambda n: olds[n]["char_start"])
        positions = _occurrences(text, scanned, firsts, lasts)
        chosen = _assignment([olds[n]["char_start"] for n in members], positions)
        for n, at in zip(members, chosen):
            if at is not None:
                places[n] = (firsts[at], lasts[at + len(text)] + 1, at)
    return places


def _cited(old: dict, paragraphs: set[int], scanned: Scanned) -> bool:
    cited_by = set().union(*(scanned.paragraph_citekeys[p] for p in paragraphs))
    aligned = old.get("aligned_citekeys")
    if aligned:
        return bool(cited_by & set(aligned))
    return old["cites_source"] or old["citekey"] in cited_by


def _moved(old: dict, scanned: Scanned, place: tuple[int, int, int]) -> dict:
    start, end, at = place
    run = scanned.words[start:end]
    paragraphs = {w.paragraph for w in run}
    strs = scanned.word_strs
    return {
        **old,
        "start": start,
        "span_words": end - start,
        "line": _line_at(scanned.newlines, at),
        "char_start": at,
        "char_end": run[-1].char_end,
        "fragment": " ".join(strs[start:end]),
        "context": " ".join(strs[max(0, start - 6) : min(len(strs), end + 6)]),
        "cites_source": _cited(old, paragraphs, scanned),
        "quoted": _run_is_quoted(run),
        "paragraph": min(paragraphs) + 1,
        "end_paragraph": max(paragraphs) + 1,
        "aligned_citekeys": old.get("aligned_citekeys") or [],
        "names": names_heavy(old["draft_text"]),
        "source_text": old.get("source_text"),
        "score": old.get("score"),
    }


def _overlapped(found: dict, lexical: list[dict]) -> bool:
    end = found["start"] + found["span_words"]
    return any(
        other["citekey"] == found["citekey"]
        and other["start"] < end
        and found["start"] < other["start"] + other["span_words"]
        for other in lexical
    )


def kept_embedding(filed: list[dict], scanned: Scanned) -> tuple[list[dict], int]:
    """The filed embedding findings whose exact words are still in the draft, moved to where they
    now are, and how many were dropped because their words changed. Never relocated by similarity.
    One that a lexical finding for the same paper now overlaps is dropped, uncounted, as the scan
    does.
    """
    firsts = {w.char: i for i, w in enumerate(scanned.words)}
    lasts = {w.char_end: i for i, w in enumerate(scanned.words)}
    olds = [f for f in filed if f.get("tier") == "embedding"]
    kept, changed = [], 0
    for old, place in zip(olds, _places(olds, scanned, firsts, lasts)):
        if place is None:
            changed += 1
            continue
        found = _moved(old, scanned, place)
        if not _overlapped(found, scanned.findings):
            kept.append(found)
    return kept, changed


def not_allowlisted(kept: list[dict], scanned: Scanned) -> tuple[list[dict], int]:
    """As the full scan reports, and how many the allowlist, which may have grown since that scan,
    now accounts for.
    """
    left = []
    for found in kept:
        words = scanned.word_strs[found["start"] : found["start"] + found["span_words"]]
        covered = sum(_mask_allowlisted(words, scanned.allowlist))
        if not covered or len(words) - covered >= scanned.min_run:
            left.append(found)
    return left, len(kept) - len(left)
