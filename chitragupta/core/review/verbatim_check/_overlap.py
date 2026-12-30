"""`overlap` and `locate`: the two CLI modes nothing else shares."""

import re
from collections.abc import Sequence
from pathlib import Path
from typing import TypedDict

from chitragupta.core import overlap, results
from chitragupta.core import review
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.draft import citation_gate
from chitragupta.core.markup import _latex_cites
from chitragupta.core.review.verbatim_check._corpus import norm, pages, sentences_citing
from chitragupta.core.review.verbatim_check._masking import _blank_spans


def _uncited(text: str, *, latex: bool) -> str:
    """Spaces, not "": deleting a citation welds its neighbours into one token and can drop a run
    below the floor.
    """
    clean = re.sub(r"\[@[^\]]+\]", " ", text)
    return _blank_spans(clean, _latex_cites.command_spans(clean)) if latex else clean


def _gram_hit_runs(draft_hashes: list[int], grams: dict[int, int]) -> list[list[tuple[int, int]]]:
    """Broken wherever a hash is absent."""
    run: list[tuple[int, int]] = []
    runs: list[list[tuple[int, int]]] = []
    for j, gh in enumerate(draft_hashes):
        if gh in grams:
            run.append((j, grams[gh]))
        else:
            if run:
                runs.append(run)
            run = []
    if run:
        runs.append(run)
    return runs


class OverlapRun(TypedDict):
    words: int
    page: int
    fragment: str
    context: str


class VerbatimOverlapPayload(Envelope, results.Noted):
    citekey: str
    n: int
    source_found: bool
    runs: list[OverlapRun]


class LocateHit(TypedDict):
    page: int
    score: float


class LocatePhrase(TypedDict):
    phrase: str
    best: list[LocateHit]


class VerbatimLocatePayload(Envelope, results.Noted):
    citekey: str
    pages: int
    phrases: list[LocatePhrase]


OVERLAP = Invocation(
    "review verbatim overlap",
    Positional("draft", kind="path"),
    Positional("citekey"),
    Option("n", "--n", kind="int", default=8),
)
LOCATE = Invocation("review verbatim locate", Positional("citekey"), Positional("phrases"))


# Only the 25 longest runs are kept: all the report ever shows.
@results.command(OVERLAP)
def build_verbatim_overlap(draft: Path, citekey: str, n: int = 8) -> VerbatimOverlapPayload:
    """Compares the ledger's parsed text, not `pdftotext`: the only text a `docling` corpus has."""
    draft_path = review.reviewable(draft)
    item = overlap.ledger_item(citekey)
    if item is None:
        return VerbatimOverlapPayload(citekey=citekey, n=n, source_found=False, runs=[])
    pdf_hash, parsed_path = item
    grams = overlap.grams_for_citekey(citekey, pdf_hash, parsed_path, n)
    latex = citation_gate.is_latex(draft_path)
    hits = []
    for s in sentences_citing(str(draft_path), citekey):
        w = norm(_uncited(s, latex=latex))
        draft_hashes = overlap.gram_hashes(w, n)
        for r in _gram_hit_runs(draft_hashes, grams):
            start = r[0][0]
            length = r[-1][0] + n - start
            hits.append((length, r[0][1], " ".join(w[start : start + length]), s[:80]))
    hits.sort(reverse=True)
    runs = [
        OverlapRun(words=length, page=pg, fragment=frag, context=ctx)
        for length, pg, frag, ctx in hits[:25]
    ]
    return VerbatimOverlapPayload(citekey=citekey, n=n, source_found=True, runs=runs)


@results.command(LOCATE)
def build_verbatim_locate(citekey: str, phrases: Sequence[str]) -> VerbatimLocatePayload:
    src_pages = pages(citekey)
    found = []
    for phrase in phrases:
        keys = [w for w in norm(phrase) if len(w) > 3]
        best = []
        for i, pg in enumerate(src_pages, 1):
            w = set(norm(pg))
            score = sum(1 for k in keys if k in w)
            best.append((score / max(len(keys), 1), i))
        best.sort(reverse=True)
        top = [LocateHit(page=i, score=score) for score, i in best[:4]]
        found.append(LocatePhrase(phrase=phrase, best=top))
    return VerbatimLocatePayload(citekey=citekey, pages=len(src_pages), phrases=found)
