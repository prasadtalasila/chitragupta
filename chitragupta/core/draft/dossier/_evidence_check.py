"""A2's self-check (#306, plans/a2-claim-quote-split.md): does a
`claim:` in evidence.md merely restate its own `quote:` with the words
moved? Advisory only, and the similarity number is *reported, never
optimised*: it must not become an acceptance criterion.

Reuses `overlap_skipgram.stem_filter` (stemming survives rewording) but
not its family split or `DEFAULT_N=5`: a claim/quote pair is a sentence,
and at n=5 a short pair never forms a gram. Legacy `support:`-only
blocks have no `claim:` and are skipped.
"""

import re
from pathlib import Path
from typing import TypedDict

from chitragupta.core import results
from chitragupta.core.draft.dossier import _resolve_dossier, draft_relpath
from chitragupta.core.draft.dossier._citekeys import duplicate_evidence_keys, evidence_blocks
from chitragupta.core.overlap_index import _norm, gram_hashes
from chitragupta.core.overlap_skipgram import stem_filter
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Positional
from chitragupta.core.refusals import NotFound

# A bigram (tests/core/draft/test_dossier.py TestOverlapScore): reworded quotes score
# 0.5-0.75 at n=2, genuine restatements ~0.08; n=3 collapses a short
# reworded fixture to 0.33, so n=2 is the width that separates every one.
_NGRAM = 2

# Inside the 0.08-0.5 gap, nearer the reworded side, so a restatement
# drifting toward its source's wording still passes.
_OVERLAP_THRESHOLD = 0.5

# `[ \t]*`, not `\s*`: a swallowed newline let an empty `quote:` read the
# next note as the quote.
_FIELD = re.compile(r"^-?\s*(?P<field>claim|quote|relevance|support):[ \t]*", re.MULTILINE)

# Stripped from a `quote:` value (#1174): a trailing page locator, which
# leaves `p24` behind that no source contains, and one pair of double
# quotation marks. A hand-written page is dropped, not compared. A dot or
# space must follow `p`/`pp`, so a study label like `(P1)` stays.
_LOCATOR = re.compile(
    r"\s*[(\[]\s*(?:pages?\s+|pp?\.\s*|pp?\s+)\d+(?:\s*[-\u2013]\s*\d+)?\s*[)\]]\s*\.?\s*$",
    re.IGNORECASE,
)
_DOUBLE_MARKS = '"\u201c\u201d'

# A margin line shaped like another field (lowercase, up to three words,
# colon) ends the value above, or a note under a `quote:` was checked as
# the quotation. Indented continuations and capitalised wraps continue.
# Cost: a margin wrap like "as follows: ..." reads as a field; quotes are
# one line, and on the owner's 122 quotes this cut none.
# A `figures (<section>):` line also ends the value above: its section
# heading may hold any characters, so it cannot match the shape above.
_OTHER_FIELD = re.compile(
    r"^(?:- )?(?:[a-z][a-z0-9_-]*(?: [a-z0-9_-]+){0,2}:(?:\s|$)|figures \()", re.MULTILINE
)
_FIGURES = re.compile(r"^-?\s*figures \((?P<rest>.*?)\r?$", re.MULTILINE)


def _values(block: str) -> list[tuple[str, str]]:
    """Every non-empty `field: value` in `block`, in file order; the one
    reading `fields`, `quotes` and `repeated_fields` share."""
    matches = list(_FIELD.finditer(block))
    found = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(block)
        value = block[match.end() : end]
        other = _OTHER_FIELD.search(value, value.find("\n") + 1) if "\n" in value else None
        value = (value[: other.start()] if other else value).strip()
        if value:
            found.append((match.group("field"), value))
    return found


def fields(block: str) -> dict[str, str]:
    """`block`'s fields, keyed by name, the first value of each.

    The one `evidence.md` field parser. `quote:` may repeat (#1174), so
    callers read `quotes()`; repeats of the other fields are what
    `repeated_fields` warns about.
    """
    found: dict[str, str] = {}
    for name, value in _values(block):
        found.setdefault(name, value)
    return found


def normalise_quote(value: str) -> str:
    """`value` without a trailing page locator or one surrounding pair of
    double quotation marks, repeated until neither is left.

    The pair comes off only when no other double mark is inside it, so
    `\u201cTwin\u201d is used loosely, as is \u201cshadow\u201d` -- which
    opens and closes with a mark that belongs to a quoted word -- keeps
    every mark it has.
    """
    text = value.strip()
    while True:
        before = text
        text = _LOCATOR.sub("", text).strip()
        inner = text[1:-1]
        if (
            len(text) >= 2
            and text[0] in '"\u201c'
            and text[-1] in '"\u201d'
            and not any(mark in inner for mark in _DOUBLE_MARKS)
        ):
            text = inner.strip()
        if text == before:
            return text


def quotes(block: str) -> list[str]:
    """Every `quote:` in `block`, normalised (`normalise_quote`), in file
    order, an identical repeat counted once."""
    found: list[str] = []
    for name, value in _values(block):
        quote = normalise_quote(value) if name == "quote" else ""
        if quote and quote not in found:
            found.append(quote)
    return found


def figure_fields(block: str) -> list[tuple[str, str]]:
    """`(section, cite)` for each cite on a `- figures (<section>): ...`
    line, in file order. The section ends at the last `): ` before the
    first cite, so a heading holding `(` `)` or `:` stays whole."""
    found = []
    for match in _FIGURES.finditer(block):
        rest = match.group("rest")
        first = rest.find("[@")
        end = rest.rfind("): ", 0, first) if first > 0 else -1
        if end < 0:
            continue
        section = rest[:end].strip()
        found.extend(
            (section, cite.strip().removesuffix("(next paragraph)").strip())
            for cite in rest[end + 3 :].split(";")
            if "[@" in cite
        )
    return found


def repeated_fields(block: str) -> dict[str, int]:
    """field -> count, for each single-valued field written more than
    once in `block`. Only the first is ever read, so the rest would
    otherwise be dropped without a word."""
    counts: dict[str, int] = {}
    for name, _ in _values(block):
        counts[name] = counts.get(name, 0) + 1
    return {name: n for name, n in counts.items() if n > 1 and name != "quote"}


def overlap_score(claim: str, quote: str) -> "float | None":
    """The share of `quote`'s stemmed content-word bigrams that also
    appear in `claim`, order-blind so a pure rewording still scores near 1.0.

    `None` if `quote` forms no bigram: a zero would claim the pair was
    checked and found clean. Normalised by the quote, so it catches "the
    quote with its words moved", not paste-then-summarize.
    """
    quote_stems, _ = stem_filter(_norm(quote))
    if len(quote_stems) < _NGRAM:
        return None
    claim_stems, _ = stem_filter(_norm(claim))
    quote_grams = set(gram_hashes(quote_stems, _NGRAM))
    claim_grams = set(gram_hashes(claim_stems, _NGRAM)) if len(claim_stems) >= _NGRAM else set()
    return len(quote_grams & claim_grams) / len(quote_grams)


def reworded_claims(dossier: Path) -> dict[str, list[tuple[int, int, float]]]:
    """citekey -> (quote's position, quotes in its block, overlap score),
    for every `quote:` whose block's `claim:` scores at or above
    `_OVERLAP_THRESHOLD` against it.
    """
    found: dict[str, list[tuple[int, int, float]]] = {}
    for citekey, block in evidence_blocks(dossier).items():
        claim = fields(block).get("claim")
        if not claim:
            continue
        block_quotes = quotes(block)
        for index, quote in enumerate(block_quotes, start=1):
            score = overlap_score(claim, quote)
            if score is not None and score >= _OVERLAP_THRESHOLD:
                found.setdefault(citekey, []).append((index, len(block_quotes), score))
    return found


class DuplicateEntry(TypedDict):
    citekey: str
    count: int


class RepeatedEntry(TypedDict):
    citekey: str
    field: str
    count: int


class FindingEntry(TypedDict):
    citekey: str
    index: int
    of: int
    score: float


class DossierCheckEvidencePayload(Envelope, results.Noted):
    """`score` is whether to show each finding's score: behind `--score`
    so a drafting run is not handed a number to reword against (R3)."""

    score: bool
    duplicates: list[DuplicateEntry]
    repeated: list[RepeatedEntry]
    findings: list[FindingEntry]


CHECK_EVIDENCE = Invocation(
    "draft dossier check-evidence", Positional("draft", kind="path"), Flag("score", "--score")
)


@results.command(CHECK_EVIDENCE)
def build_dossier_check_evidence(draft: str, *, score: bool = False) -> DossierCheckEvidencePayload:
    """Advisory, never a verdict: it exits 0 whatever it finds."""
    target = _resolve_dossier(Path(draft))
    if not target.is_dir():
        raise NotFound(
            f"No dossier at {draft_relpath(target)}. Create one with "
            f"`python -m chitragupta.draft dossier init {draft} --genre <genre>`."
        )
    duplicates = [
        DuplicateEntry(citekey=key, count=count)
        for key, count in duplicate_evidence_keys(target).items()
    ]
    repeated = [
        RepeatedEntry(citekey=key, field=name, count=count)
        for key, block in evidence_blocks(target).items()
        for name, count in repeated_fields(block).items()
    ]
    findings = [
        FindingEntry(citekey=key, index=index, of=of, score=value)
        for key, hits in reworded_claims(target).items()
        for index, of, value in hits
    ]
    return DossierCheckEvidencePayload(
        score=score, duplicates=duplicates, repeated=repeated, findings=findings
    )
