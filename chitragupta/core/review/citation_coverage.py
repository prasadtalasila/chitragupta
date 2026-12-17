"""Citation-coverage report: how much of what retrieval surfaced actually
made it into a draft's citations.

A citekey retrieval scored well but the draft never cites means a skipped
source or a too-broad query; one cited but not surfaced is usually another
query's, shown so the report is not misread as a gap-finder. A review aid:
informational, never a gate, no write lock. Stdout by default; `--write`
files `content/review/<topic>/<stem>.coverage.md` for diffing later.
Stdlib-only.

Usage:
    python -m chitragupta.review coverage <draft.md> --query "topic one" --query "topic two" [--k 5]
    python -m chitragupta.review coverage <draft.md> --query "topic one" --write
"""

import hashlib
import time
from datetime import date
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NotRequired, TypedDict

from chitragupta.core.draft import retrieval
from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.draft.retrieval_added import SPELLING, describe
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._retrieval import recorded_queries
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.review import (
    _citation_coverage_render,
    _coverage_reject,
    _coverage_run,
    candidates,
)
from chitragupta.core.review._coverage_place import fold
from chitragupta.core.review.candidates import CoverageCard
from chitragupta.core.review._coverage_findings import (
    CITED_OUTSIDE_CANDIDATES,
    UNCITED_CANDIDATES,
    CoverageHit,
    cited_citekeys,
)
from chitragupta.core.review._coverage_passage import CoveragePassage, snippet_passage


class CoverageFinding(TypedDict):
    id: str
    citekey: str
    title: str | None
    status: str
    # Uncited candidates only: every query that surfaced the paper, and the
    # passage its best-ranked snippet came from.
    queries: NotRequired[list[CoverageHit]]
    passage: NotRequired[CoveragePassage | None]


class CoverageReport(review.AidEnvelope):
    queries: list[str]
    k: int
    coverage_pct: float | None
    candidates_total: int
    cited_candidates_total: int
    findings: list[CoverageFinding]
    corrections: NotRequired[dict[str, str]]


class CoveragePayload(CoverageReport, results.Noted):
    written: dict[str, str]
    # With --section, --reject or --unreject, as `review agenda --accept`
    # reports what it changed: the filed report is read, never re-run.
    # `section` is the first card whose heading matches; `sections` is every one.
    section: NotRequired[CoverageCard]
    sections: NotRequired[list[CoverageCard]]
    rejected_now: NotRequired[list[str]]
    reasoned_now: NotRequired[list[str]]
    unrejected_now: NotRequired[list[str]]


@dataclass
class CoverageResult:
    candidates: dict[str, str] = field(default_factory=dict)  # citekey -> title
    cited: set[str] = field(default_factory=set)  # every citekey actually cited in the draft
    # query -> the spelling corrections it was ranked with (#1232)
    corrections: dict[str, str] = field(default_factory=dict)
    # citekey -> (query, rank, snippet) for every query that surfaced it, in query order
    hits: dict[str, list[tuple[str, int, str]]] = field(default_factory=dict)

    @property
    def cited_candidates(self) -> set[str]:
        return set(self.candidates) & self.cited

    @property
    def uncited_candidates(self) -> set[str]:
        return set(self.candidates) - self.cited

    @property
    def cited_outside_candidates(self) -> set[str]:
        """Cited, but outside what this report's queries cover; not a
        problem by itself."""
        return self.cited - set(self.candidates)

    @property
    def coverage_pct(self) -> float | None:
        if not self.candidates:
            return None
        return 100.0 * len(self.cited_candidates) / len(self.candidates)


def compute_coverage(draft_path: Path, queries: list[str], k: int = 5) -> CoverageResult:
    candidates: dict[str, str] = {}
    corrections: dict[str, str] = {}
    hits: dict[str, list[tuple[str, int, str]]] = {}
    for query in queries:
        for rank, result in enumerate(retrieval.search(query, k=k), 1):
            candidates[result.citekey] = result.title
            hits.setdefault(result.citekey, []).append((query, rank, result.snippet))
        corrected = [a for a in retrieval.query_terms(query)[1] if a.source == SPELLING]
        if corrected:
            corrections[query] = describe(corrected)
    return CoverageResult(
        candidates=candidates,
        cited=cited_citekeys(draft_path),
        corrections=corrections,
        hits=hits,
    )


def finding_id(citekey: str, status: str) -> str:
    """A finding's name, stable across runs and position-free."""
    digest = hashlib.sha256(f"{citekey}\x00{status}".encode())
    return digest.hexdigest()[:12]


def _uncited(result: CoverageResult, key: str) -> CoverageFinding:
    hits = result.hits.get(key, [])
    best = min(hits, key=lambda hit: hit[1]) if hits else None
    return CoverageFinding(
        id=finding_id(key, UNCITED_CANDIDATES),
        citekey=key,
        title=result.candidates[key],
        status=UNCITED_CANDIDATES,
        queries=[CoverageHit(query=query, rank=rank) for query, rank, _ in hits],
        passage=snippet_passage(key, best[2], result.candidates[key]) if best else None,
    )


def _findings(result: CoverageResult) -> list[CoverageFinding]:
    """One object per itemised citekey; unconditional, since an empty
    candidate set still leaves cited-outside findings."""
    findings = [_uncited(result, key) for key in sorted(result.uncited_candidates)]
    findings += [
        CoverageFinding(
            id=finding_id(key, CITED_OUTSIDE_CANDIDATES),
            citekey=key,
            title=None,
            status=CITED_OUTSIDE_CANDIDATES,
        )
        for key in sorted(result.cited_outside_candidates)
    ]
    return findings


def coverage_payload(
    draft_path: Path, queries: list[str], k: int, result: CoverageResult, command: str
) -> CoverageReport:
    """The findings the report prints, as data."""
    payload = review.envelope(draft_path, "coverage", command)
    payload.update(
        {
            "queries": queries,
            "k": k,
            "coverage_pct": result.coverage_pct,
            "candidates_total": len(result.candidates),
            "cited_candidates_total": len(result.cited_candidates),
            "findings": _findings(result),
        }
    )
    if result.corrections:
        payload["corrections"] = result.corrections
    return payload


INVOCATION = Invocation(
    "review coverage",
    Positional("draft", kind="path"),
    Option("queries", "--query", kind="append"),
    Option("k", "--k", kind="int", default=5),
    Flag("write", "--write"),
    Option("section", "--section"),
    Option("reject", "--reject", recorded=False),
    Option("reason", "--reason", recorded=False),
    Option("unreject", "--unreject", recorded=False),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
)


def _filed_payload(draft: Path, command: str) -> CoverageReport:
    filed = _coverage_reject.current_report(draft)
    payload = review.envelope(draft, "coverage", command)
    payload.update(
        {
            key: filed[key]
            for key in CoverageReport.__annotations__
            if key in filed and key not in payload
        }
    )
    return payload


def _section(draft: Path, heading: str) -> list[CoverageCard]:
    cards = candidates.build_candidates(draft)["cards"]
    found = [c for c in cards if c["heading"] and fold(c["heading"]) == fold(heading)]
    if not found:
        raise UsageRefused(f"{draft.name} has no section {heading!r} with recorded queries.")
    return found


def _flagged(draft: Path, flags: dict, envelope: Envelope, notes: list[str]) -> CoveragePayload:
    """--section, --reject or --unreject, from the filed report: no search."""
    report = review.placed(envelope, _filed_payload(draft, envelope["command"]))
    extra: dict = {}
    if flags["reject"]:
        done, _ = _coverage_reject.reject_or_amend(
            draft, flags["reject"], flags["reason"], today=date.today()
        )
        extra[f"{done}_now"] = [flags["reject"]]
    if flags["unreject"]:
        _coverage_reject.unreject(draft, flags["unreject"])
        extra["unrejected_now"] = [flags["unreject"]]
    if flags["section"]:
        extra["sections"] = _section(draft, flags["section"])
        extra["section"] = extra["sections"][0]
    if candidates.report_state(draft) == "stale":
        notes.append(f"stale: run `review coverage {draft} --write` to search again")
    payload = CoveragePayload(**report, written={}, **extra)
    review.show(payload)
    return payload


@results.command(INVOCATION)
def build_coverage(
    draft: Path,
    queries: Sequence[str],
    *,
    k: int = 5,
    formats: Sequence[str] = review.FORMATS,
    write: bool = False,
    section: str | None = None,
    reject: str | None = None,
    reason: str | None = None,
    unreject: str | None = None,
    envelope: Envelope,
    notes: list[str],
) -> CoveragePayload:
    draft_path = review.reviewable(draft)
    flags = {"section": section, "reject": reject, "reason": reason, "unreject": unreject}
    if section or reject or unreject:
        return _flagged(draft_path, flags, envelope, notes)
    queries = list(queries or ()) or recorded_queries(dossier_dir(draft_path))
    if not queries:
        raise NotFound(
            f"{draft_path.name} has no recorded retrieval queries; pass --query, "
            "since coverage never makes one up."
        )
    started = time.monotonic()
    result = compute_coverage(draft_path, queries, k=k)
    command = envelope["command"]
    report = review.placed(envelope, coverage_payload(draft_path, queries, k, result, command))
    written = review.show_then_file(
        draft_path,
        "coverage",
        report,
        lambda: _citation_coverage_render.render_markdown(draft_path, queries, k, result, command),
        formats,
        filing=write,
        notes=notes,
    )
    if write:
        _coverage_run.record(draft_path, time.monotonic() - started)
    return CoveragePayload(**report, written=written)
