"""Claim-support report: does the cited source actually entail the
claim citing it -- scored by a real NLI entailment model, never
lexical overlap.

A subtly misstated paraphrase passes the gate, the verbatim scan and
lexical provenance; only entailment catches it. Reuses
citation_provenance.claims() and passages.source_passages(); the
Entailer (chitragupta/core/review/entailment.py) is injected so this logic tests with
no model.

Ranked, never banded: retrieval already chose these passages by
similarity, so a band would claim precision the corpus does not support
(docs/REVIEW.md). Surfaced, never repaired unattended: a reviser chasing
the score would make a claim look supported without making it so
(docs/AUTO-IMPROVEMENT-RATIONALE.md). Needs the `enrich` extra; exit 0
whatever it finds.

Usage:
    python -m chitragupta.review support content/drafts/<slug>.md
    python -m chitragupta.review support <draft.md> --json --write
"""

import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft import citation_gate
from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.refusals import ToolMissing
from chitragupta.core.review import entailment
from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.draft.passages import Passage, distinctive, source_passages
from chitragupta.core.review import _claim_support_render as _render
from chitragupta.core.review import _support_run
from chitragupta.core.review import citation_provenance


class ScoredPassage(TypedDict):
    page: int | None
    digest: str


class SupportFinding(TypedDict):
    id: str
    line: int
    citekey: str
    claim: str
    score: float
    note: str | None
    passage: ScoredPassage | None


class SupportReport(review.AidEnvelope):
    scored: int
    unscoreable: dict[str, str]
    findings: list[SupportFinding]


class SupportPayload(SupportReport, results.Noted):
    written: dict[str, str]


@dataclass
class Finding:
    line: int
    citekey: str
    claim: str
    score: float
    passage: Passage | None = None
    note: str | None = None


@dataclass
class Report:
    draft: Path
    findings: list[Finding] = field(default_factory=list)
    unscoreable: dict[str, str] = field(default_factory=dict)


# A heading asserts nothing, yet `_score_claim`'s max() would report one
# that scores well as the best support: a filter, not a penalty (#719).
# `list_item`, `table` and `formula` stay because they can carry real
# assertions. A None label (pre-labelling sidecar) is kept, or those
# sources would silently move to `unscoreable`.
_NOT_A_PREMISE = frozenset({"section_header"})


def _quotable(passages: list[Passage]) -> list[Passage]:
    """Passages usable as an entailment premise: real text, not a label
    `_NOT_A_PREMISE` names. Both call sites use this, so the "anything to
    score" gate and `_score_claim` agree on the premise set.
    """
    return [p for p in passages if p.quotable and p.label not in _NOT_A_PREMISE]


# A lexical pre-rank of the premises the model sees (#693: 725-887 pairs
# per citation, docs/PERFORMANCE.md). Off by default and should stay off:
# swept k = 8..128 it damaged the report at every k (bench/RESULTS.md,
# 2026-09-09). Lexical pre-ranking is ruled out, not a cap; a semantic
# pre-rank is untested. Kept to make that experiment cheap. Pinned: it
# ranks only what `_quotable` kept, and ties keep document order so a
# re-run reports the same best passage (R2).
def _ranked(claim: str, passages: list[Passage], top_k: int | None) -> list[Passage]:
    """`passages`, cut to the `top_k` sharing most distinctive words with
    `claim` -- or unchanged when `top_k` is None."""
    if top_k is None or len(passages) <= top_k:
        return passages
    wanted = distinctive(claim)
    return sorted(passages, key=lambda p: -len(wanted & p.words))[:top_k]


# Only called after `build_report` confirmed `_quotable` is non-empty, and
# `_ranked` never shortens to zero (top_k >= 1 is enforced at config load),
# so no empty-result guard and no `| None`.
def _score_claim(
    entailer, claim: str, passages: list[Passage], top_k: int | None = None
) -> tuple[float, Passage]:
    """Best-scoring quotable passage for `claim`, over at most `top_k`."""
    quotable = _ranked(claim, _quotable(passages), top_k)
    scores = entailer.score([(p.text, claim) for p in quotable])
    best_index = max(range(len(scores)), key=scores.__getitem__)
    return scores[best_index], quotable[best_index]


def build_report(draft_path: Path, entailer, top_k: int | None = None) -> Report:
    text = Path(draft_path).read_text(encoding="utf-8")
    report = Report(draft=Path(draft_path))
    with ledger.reading() as con:
        cache: dict[str, tuple[list[Passage], str | None]] = {}
        latex = citation_gate.is_latex(draft_path)
        for line_no, citekey, claim in citation_provenance.claims(text, latex=latex):
            if citekey not in cache:
                cache[citekey] = source_passages(con, citekey)
            passages, reason = cache[citekey]
            if not _quotable(passages):
                # A source with readable text can still offer no premise
                # if every readable passage is a heading.
                report.unscoreable[citekey] = reason or (
                    "the source's only readable passages are section headings, "
                    "which assert nothing to score a claim against"
                    if any(p.quotable for p in passages)
                    else "the source's passages carry no readable text to score "
                    "against (page-level only)"
                )
                score, passage, note = 0.0, None, report.unscoreable[citekey]
            else:
                score, passage = _score_claim(entailer, claim, passages, top_k)
                note = None
            report.findings.append(
                Finding(
                    line=line_no,
                    citekey=citekey,
                    claim=claim,
                    score=score,
                    passage=passage,
                    note=note,
                )
            )
    report.findings.sort(key=lambda f: (f.score, f.line))
    return report


def _scored(draft_path: Path) -> Report:
    """The scored report; `ToolMissing`, with exit code 0, when the
    entailer is not installed or its model will not load: an unbuilt
    optional check is not a failure."""
    entailer, reason = entailment.open_entailer()
    if entailer is None:
        raise ToolMissing(reason, exit_code=0)
    # Resolved here so the CLI obeys config while bench/bench_support_topk.py
    # pins k per arm at the call site.
    try:
        return build_report(draft_path, entailer, config.SUPPORT_PREMISE_TOPK)
    except entailment.EntailmentUnavailable as unavailable:
        # The model loads at the first claim scored (#977).
        raise ToolMissing(str(unavailable), exit_code=0) from unavailable


INVOCATION = Invocation(
    "review support",
    Positional("draft", kind="path"),
    Flag("write", "--write"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
    slow=True,
)


@results.command(INVOCATION)
def build_support(
    draft: Path,
    *,
    formats: Sequence[str] | None = review.FORMATS,
    write: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> SupportPayload:
    """`formats` None: the formats already filed, so no older render is left."""
    draft_path = review.reviewable(draft)
    if formats is None:
        formats = review.filed_formats(draft_path, "support")
    started = time.monotonic()
    report = _scored(draft_path)
    found = _render.findings(report)
    command = envelope["command"]
    payload = review.placed(envelope, _render.support_payload(report, command))
    written = review.show_then_file(
        draft_path,
        "support",
        payload,
        lambda: _render.render_markdown(report, command, found),
        formats,
        filing=write,
        notes=notes,
    )
    if written:
        _support_run.record(draft_path, time.monotonic() - started)
    return SupportPayload(**payload, written=written)
