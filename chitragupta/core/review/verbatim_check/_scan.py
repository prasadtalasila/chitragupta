"""`scan`'s orchestrator: union every detection tier, dedupe, bucket by severity, and the published
finding shape both `scan` and `recheck` read.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, get_args

from chitragupta.core import overlap
from chitragupta.core.corpus import ledger
from chitragupta.core.review.verbatim_check import lexical_scan
from chitragupta.core.review.verbatim_check._embed import _embed_tier_findings
from chitragupta.core.review.verbatim_check._names import names_heavy


@dataclass(frozen=True)
class ScanResult:
    findings: list[dict]
    min_run: int
    gap: int = 1
    limit: int | None = None
    suppressed: int = 0
    not_run: list[dict] = field(default_factory=list)


def require_ledger() -> None:
    """With no ledger every tier compares nothing: `scan` would read as a checked draft, and
    `recheck` as every finding resolved.
    """
    ledger.read_connection().close()


def scan_findings(
    draft: str | Path, min_run: int | None = None, gap: int = 1, limit: int | None = None
) -> tuple[list[dict], int, int, list[dict]]:
    """Returns `(findings, min_run, suppressed, not_run)`: findings deduped and longest-first;
    `suppressed` is what the allowlist dropped; `not_run` is one `{"tier", "reason", "partial"}` per
    coverage gap (#499), since an empty embedding tier may mean "checked, nothing", "never ran" or
    "ran on part".

    Never raises for "nothing found"; raises `ValueError` for a request it cannot honour, which the
    CLI makes exit 2. A finding is dropped only when the allowlist leaves less than `min_run` of it.
    """
    if min_run is None:
        min_run = overlap.DEFAULT_N
    lexical = lexical_scan.scan(Path(draft), min_run, gap)

    # This tier already filters against these spans before its cap (#499).
    embed_findings, embed_suppressed, embed_reasons = _embed_tier_findings(
        draft, lexical.context, lexical.findings
    )

    findings = lexical.findings + embed_findings
    suppressed = lexical.suppressed + embed_suppressed
    # Embedding first: readers take `tiers_not_run[0]` as the restatement tier's.
    not_run = [{"tier": "embedding", **entry} for entry in embed_reasons] + lexical.not_run

    # Longest first, no silent truncation unless --limit asks.
    for f in embed_findings:
        f["names"] = names_heavy(f.get("draft_text") or "")
    findings.sort(key=lambda f: (-f["span_words"], f["citekey"], f["start"]))
    if limit is not None:
        findings = findings[:limit]
    return findings, min_run, suppressed, not_run


# Project-wide reading guidance, not a flag.
LONG_RUN_WORDS = 15

# Most-damning first; quoted-and-cited is likeliest a legitimate quotation.
Severity = Literal["long", "short", "quoted"]
BUCKET_ORDER = get_args(Severity)


def _bucket(finding: dict) -> str:
    """`quoted` only when also cited: a quoted-but-uncited run is the one most worth reading first.
    Length uses `matched_words`, not `span_words`, which for skip-grams can stretch across many
    stopwords on little evidence.
    """
    if finding["quoted"] and finding["cites_source"]:
        return "quoted"
    return "long" if finding["matched_words"] >= LONG_RUN_WORDS else "short"


def _bucket_title(bucket: str) -> str:
    """`"words of evidence"`, not `"matched words"`: on the embedding tier the field is the aligned
    width, not shared wording.
    """
    if bucket == "long":
        return f"Long runs (>= {LONG_RUN_WORDS} words of evidence)"
    if bucket == "short":
        return "Short runs"
    return "Quoted runs"


# The published finding fields, in order. Spelled out so an internal key never silently joins the
# contract.
_PAYLOAD_FIELDS = (
    "id",
    "citekey",
    "page",
    "end_page",
    "tier",
    "span_words",
    "matched_words",
    "start",
    "line",
    "paragraph",
    "end_paragraph",
    "char_start",
    "char_end",
    "draft_text",
    "fragment",
    "context",
    "cites_source",
    "quoted",
    # `None` on deterministic tiers. Appended: `bench/`'s hand-written `KEPT_FIELDS` read
    # positionally.
    "score",
    # `None` where `fragment` is both sides.
    "source_text",
    # A short run mostly of copied proper names (#1187): the agenda surfaces it to a person instead
    # of marking it unattended.
    "names",
    # `[]` where a filed report predates it, so a reader falls back to the filed `cites_source`.
    "aligned_citekeys",
)


class VerbatimFinding(TypedDict):
    id: str
    citekey: str
    page: int
    end_page: int
    tier: Literal["exact", "skip-gram", "embedding"]
    span_words: int
    matched_words: int
    start: int
    line: int
    paragraph: int
    end_paragraph: int
    char_start: int
    char_end: int
    draft_text: str
    fragment: str
    context: str
    cites_source: bool
    quoted: bool
    score: float | None
    source_text: str | None
    names: bool
    aligned_citekeys: list[str]
    severity: Severity


class TierNotRun(TypedDict):
    tier: Literal["embedding", "exact", "skip-gram"]
    reason: str
    partial: bool
    earlier: NotRequired[bool]
    # On the `earlier` entry: that run's restatements dropped by every
    # re-file since, which no later read can count again.
    changed: NotRequired[int]
    # On the `earlier` entry: the `--limit` that may have cut that run's restatements.
    capped: NotRequired[int]


def published(finding: dict) -> VerbatimFinding:
    """One definition, since `recheck` compares fresh findings against a `scan` baseline."""
    return {
        **{field: finding[field] for field in _PAYLOAD_FIELDS},
        "severity": _bucket(finding),
    }
