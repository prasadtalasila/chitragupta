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
import shlex
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NotRequired, TypedDict

from chitragupta.core.draft import retrieval
from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.draft.retrieval_added import SPELLING, describe
from chitragupta.core.draft.citation_gate import extract_citekeys_from_line
from chitragupta.core.review import _citation_coverage_render

UNCITED_CANDIDATES = "uncited_candidates"
CITED_OUTSIDE_CANDIDATES = "cited_outside_candidates"


class CoverageFinding(TypedDict):
    id: str
    citekey: str
    title: str | None
    status: str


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


@dataclass
class CoverageResult:
    candidates: dict[str, str] = field(default_factory=dict)  # citekey -> title
    cited: set[str] = field(default_factory=set)  # every citekey actually cited in the draft
    # query -> the spelling corrections it was ranked with (#1232)
    corrections: dict[str, str] = field(default_factory=dict)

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


def cited_citekeys(draft_path: Path) -> set[str]:
    keys: set[str] = set()
    for line in draft_path.read_text(encoding="utf-8").splitlines():
        keys.update(extract_citekeys_from_line(line))
    return keys


def compute_coverage(draft_path: Path, queries: list[str], k: int = 5) -> CoverageResult:
    candidates: dict[str, str] = {}
    corrections: dict[str, str] = {}
    for query in queries:
        for result in retrieval.search(query, k=k):
            candidates[result.citekey] = result.title
        corrected = [a for a in retrieval.query_terms(query)[1] if a.source == SPELLING]
        if corrected:
            corrections[query] = describe(corrected)
    return CoverageResult(
        candidates=candidates, cited=cited_citekeys(draft_path), corrections=corrections
    )


def _command(draft_path: Path, queries: list[str], k: int, as_json: bool, write: bool) -> str:
    """The invocation recorded in the header and envelope, queries in full:
    "62% covered" means nothing without knowing of what.
    """
    parts = ["python", "-m", "chitragupta.review", "coverage", str(draft_path)]
    for query in queries:
        parts += ["--query", query]
    parts += ["--k", str(k)]
    if as_json:
        parts += ["--json"]
    if write:
        parts += ["--write"]
    return shlex.join(parts)


def finding_id(citekey: str, status: str) -> str:
    """A finding's name, stable across runs and position-free."""
    digest = hashlib.sha256(f"{citekey}\x00{status}".encode())
    return digest.hexdigest()[:12]


def _findings(result: CoverageResult) -> list[CoverageFinding]:
    """One object per itemised citekey; unconditional, since an empty
    candidate set still leaves cited-outside findings."""
    findings = [
        CoverageFinding(
            id=finding_id(key, UNCITED_CANDIDATES),
            citekey=key,
            title=result.candidates[key],
            status=UNCITED_CANDIDATES,
        )
        for key in sorted(result.uncited_candidates)
    ]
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


# `record_json` and `write` are recorded in `command` until #1275 makes it canonical.
@results.command(
    "review coverage",
    lambda a: _command(Path(a["draft"]), list(a["queries"]), a["k"], a["record_json"], a["write"]),
)
def build_coverage(
    draft: Path,
    queries: Sequence[str],
    *,
    k: int = 5,
    formats: Sequence[str] = review.FORMATS,
    record_json: bool = False,
    write: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> CoveragePayload:
    draft_path = review.reviewable(draft)
    queries = list(queries)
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
    return CoveragePayload(**report, written=written)
