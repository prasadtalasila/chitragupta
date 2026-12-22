"""`scan`'s orchestrator: union every detection tier, dedupe, bucket by
severity, and the published finding shape both `scan` and `recheck` read.
"""

from pathlib import Path
from typing import Literal, NotRequired, TypedDict, get_args

from chitragupta.core import overlap_index
from chitragupta.core.review.verbatim_check import _lexical
from chitragupta.core.review.verbatim_check._embed import _embed_tier_findings
from chitragupta.core.review.verbatim_check._names import names_heavy


def scan_findings(
    draft: str | Path, min_run: int | None = None, gap: int = 1, limit: int | None = None
) -> tuple[list[dict], int, int, list[dict]]:
    """Run `draft` through every detection tier (exact, skip-gram,
    embedding), sharing one tokenization, allowlist and newline map.
    Returns `(findings, min_run, suppressed, not_run)`: findings unioned,
    deduped and longest-first, each naming its `"tier"`; `suppressed` is
    what the allowlist dropped; `not_run` is one `{"tier", "reason",
    "partial"}` per coverage gap (#499).

    `not_run` exists because an empty tier 3 may mean "checked, nothing",
    "never ran" or "ran on part", unlike always-available tiers 1 and 2.
    Never raises for "nothing found" (a review aid); raises `ValueError`
    for a request it cannot honour (`min_run` below the n-gram size, a
    malformed allowlist), which the CLI makes exit 2. A finding is dropped
    only when the allowlist leaves less than `min_run` of it; a long lift
    merely containing an allowlisted phrase is kept.
    """
    if min_run is None:
        min_run = overlap_index.DEFAULT_N
    lexical = _lexical.scan(Path(draft), min_run, gap)

    # Tier 3 already filters against these spans before its cap (#499).
    embed_findings, embed_suppressed, embed_reasons = _embed_tier_findings(
        draft,
        lexical.words,
        lexical.word_strs,
        lexical.paragraph_citekeys,
        lexical.newlines,
        lexical.text,
        min_run,
        lexical.allowlist,
        lexical.findings,
    )

    findings = lexical.findings + embed_findings
    suppressed = lexical.suppressed + embed_suppressed
    not_run = [{"tier": "embedding", **entry} for entry in embed_reasons]

    # Longest first, no silent truncation unless --limit asks.
    for f in embed_findings:
        f["names"] = names_heavy(f.get("draft_text") or "")
    findings.sort(key=lambda f: (-f["span_words"], f["citekey"], f["start"]))
    if limit is not None:
        findings = findings[:limit]
    return findings, min_run, suppressed, not_run


# "Long" for bucketing: project-wide reading guidance, not a flag.
LONG_RUN_WORDS = 15

# Most-damning first; quoted-and-cited is likeliest a legitimate quotation.
Severity = Literal["long", "short", "quoted"]
BUCKET_ORDER = get_args(Severity)


def _bucket(finding: dict) -> str:
    """Which severity bucket the written report groups `finding` under.

    `quoted` only when also cited: a quoted-but-uncited run is the one
    most worth reading first (`_flags`). Length uses `matched_words`, not
    `span_words`, which for skip-grams can stretch across many stopwords
    on little evidence.
    """
    if finding["quoted"] and finding["cites_source"]:
        return "quoted"
    return "long" if finding["matched_words"] >= LONG_RUN_WORDS else "short"


def _bucket_title(bucket: str) -> str:
    """`"words of evidence"`, not `"matched words"`: on tier 3 the field is
    the aligned width, not shared wording, which `_words_note` denies."""
    if bucket == "long":
        return f"Long runs (>= {LONG_RUN_WORDS} words of evidence)"
    if bucket == "short":
        return "Short runs"
    return "Quoted runs"


# The published finding fields, in order. Spelled out so an internal key
# never silently joins the contract #128's buckets and #129's loop consume.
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
    # 1-based, beside `line`: both are human-readable locators.
    "paragraph",
    "end_paragraph",
    "char_start",
    "char_end",
    "draft_text",
    "fragment",
    "context",
    "cites_source",
    "quoted",
    # Tier 3's strength, `None` on deterministic tiers (#134). Appended:
    # `bench/`'s hand-written `KEPT_FIELDS` read positionally.
    "score",
    # Tier 3's source passage; `None` where `fragment` is both sides.
    "source_text",
    # A short run mostly of copied proper names (#1187): the agenda
    # surfaces it to a person instead of marking it unattended.
    "names",
    # The papers matching at the run's position; `[]` where a filed report
    # predates it, so a reader falls back to the filed `cites_source`.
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
    tier: Literal["embedding"]
    reason: str
    partial: bool
    earlier: NotRequired[bool]
    # On the `earlier` entry: that run's restatements dropped by every
    # re-file since, which no later read can count again.
    changed: NotRequired[int]


def published(finding: dict) -> VerbatimFinding:
    """One of `scan_findings`' working dicts as the payload publishes it:
    `_PAYLOAD_FIELDS` in order, plus `severity`. One definition, since
    `recheck` compares fresh findings against a `scan` baseline.
    """
    return {
        **{field: finding[field] for field in _PAYLOAD_FIELDS},
        "severity": _bucket(finding),
    }
