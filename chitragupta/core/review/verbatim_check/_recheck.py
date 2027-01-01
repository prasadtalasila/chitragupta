"""`recheck`: this scan against a recorded one, so "is this finding gone, and did the repair break
anything else" is never a model's judgement.
"""

from pathlib import Path

from chitragupta.core.overlap import chroma
from chitragupta.core.overlap.ledger_items import ledger_item
from chitragupta.core import report_staging, results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review._baseline_form import baseline_form
from chitragupta.core.review.verbatim_check._baseline import _BASELINE_FIELDS, load_baseline
from chitragupta.core.review.verbatim_check._scan import (
    VerbatimFinding,
    published,
    require_ledger,
    scan_findings,
)

BaselineFinding = baseline_form(VerbatimFinding, "BaselineFinding", _BASELINE_FIELDS)


class VerbatimRecheckPayload(review.AidEnvelope, results.Noted):
    baseline: str
    baseline_version: str | None
    min_run: int
    gap: int
    objective_before: int
    objective_after: int
    objective_delta: int
    resolved: list[BaselineFinding]
    persisting: list[VerbatimFinding]
    new: list[VerbatimFinding]
    warnings: list[str]


def _tier_drift_warnings(baseline: dict, not_run: list[dict]) -> list[str]:
    """Warns rather than refuses: the lexical tiers are unaffected and `objective()` excludes the
    embedding tier (#500). A baseline predating either field is "unknown", not "everything ran".
    """
    warnings = []
    baseline_not_run_raw = baseline.get("tiers_not_run")
    if baseline_not_run_raw is not None:
        baseline_not_run = {entry["tier"] for entry in baseline_not_run_raw}
        current_not_run = {entry["tier"] for entry in not_run}
        if baseline_not_run != current_not_run:
            warnings.append(
                "tier availability changed since the baseline: not run then "
                f"{sorted(baseline_not_run) or ['none']}, not run now "
                f"{sorted(current_not_run) or ['none']} -- embedding findings in "
                "resolved/new may reflect that rather than an edit"
            )
    baseline_corpus_key = baseline.get("corpus_key")
    current_corpus_key = chroma.corpus_key()
    if baseline_corpus_key is not None and baseline_corpus_key != current_corpus_key:
        warnings.append(
            f"corpus key changed since the baseline ({baseline_corpus_key} -> "
            f"{current_corpus_key}) -- the embedding model or corpus was rebuilt, so "
            "embedding findings are not comparable to the baseline's"
        )
    return warnings


def _seen(before: list[dict], now_ids: set[str]) -> tuple[list[dict], dict[str, int]]:
    """Baseline findings gone from this scan whose source has no text to scan are left out of both
    sides: their absence is the corpus's doing, not a repair (#1602).
    """
    keyed = [f for f in before if isinstance(f["citekey"], str)]
    gone = {f["citekey"] for f in keyed if f["id"] not in now_ids}
    unscanned = {citekey for citekey in gone if ledger_item(citekey) is None}
    left_out = [f for f in keyed if f["citekey"] in unscanned]
    unseen: dict[str, int] = {}
    for finding in left_out:
        unseen[finding["citekey"]] = unseen.get(finding["citekey"], 0) + 1
    out = {id(f) for f in left_out}
    return [f for f in before if id(f) not in out], unseen


def _unseen_warnings(unseen: dict[str, int]) -> list[str]:
    return [
        f"{count} baseline finding(s) of {citekey} not compared: {citekey} has no parsed text "
        "to scan now, so its findings are neither resolved nor counted"
        for citekey, count in sorted(unseen.items())
    ]


def recheck_findings(
    draft: str | Path, baseline: dict
) -> tuple[list[dict], list[dict], list[dict], int, int, list[str]]:
    """`(resolved, persisting, new, objective_before, objective_after, warnings)`. The floor is the
    baseline's, never a flag, or a strict scan could be compared to a lax one and read as progress.
    Two findings sharing an id understate progress, the safe direction for an acceptance test.
    """
    findings, _, _, not_run = scan_findings(draft, baseline["min_run"], baseline["gap"], None)
    payload_now = [published(f) for f in findings]
    now_ids = {f["id"] for f in payload_now}
    before, unseen = _seen(baseline["findings"], now_ids)

    before_ids = {f["id"] for f in before}
    resolved = [f for f in before if f["id"] not in now_ids]
    persisting = [f for f in payload_now if f["id"] in before_ids]
    new = [f for f in payload_now if f["id"] not in before_ids]

    # Defect buckets, deterministic tiers only: a quoted-and-cited run is a correct quotation, and
    # embedding findings move with tier availability, not edits (#500).
    def objective(items: list[dict]) -> int:
        return sum(1 for f in items if f["severity"] != "quoted" and f["tier"] != "embedding")

    warnings = _tier_drift_warnings(baseline, not_run) + _unseen_warnings(unseen)
    return resolved, persisting, new, objective(before), objective(payload_now), warnings


def recheck_payload(
    draft: str | Path,
    baseline_path: str | Path,
    baseline: dict,
    groups: tuple[list[dict], list[dict], list[dict]],
    counts: tuple[int, int],
    command: str,
    warnings: list[str] | None = None,
) -> VerbatimRecheckPayload:
    """The baseline's path, version and floor are recorded, since a verdict needs its basis."""
    resolved, persisting, new = groups
    before, after = counts
    payload = review.envelope(Path(draft), "verbatim", command)
    payload.update(
        {
            "baseline": str(baseline_path),
            "baseline_version": baseline.get("version"),
            "min_run": baseline["min_run"],
            "gap": baseline["gap"],
            "objective_before": before,
            "objective_after": after,
            "objective_delta": after - before,
            "resolved": resolved,
            "persisting": persisting,
            "new": new,
            "warnings": warnings or [],
        }
    )
    return payload


INVOCATION = Invocation(
    "review verbatim recheck",
    Positional("draft", kind="path"),
    Option("baseline", "--baseline", kind="path"),
)


# No `write`: a comparison against one baseline is stale at the next edit.
@results.command(INVOCATION)
def build_verbatim_recheck(
    draft: Path, baseline: str | Path, *, envelope: Envelope
) -> VerbatimRecheckPayload:
    path = str(review.reviewable(draft))
    try:
        loaded = load_baseline(baseline)
        review.require_baseline_for(Path(path), loaded, baseline)
        require_ledger()
        resolved, persisting, new, before, after, warnings = recheck_findings(path, loaded)
    except ValueError as exc:
        # An unusable baseline, or a floor the index cannot honour: a usage error.
        raise UsageRefused(str(exc)) from exc
    groups, counts = (resolved, persisting, new), (before, after)
    payload = recheck_payload(path, baseline, loaded, groups, counts, envelope["command"], warnings)
    return review.placed(envelope, payload)
