"""`agenda --baseline`: this agenda against a recorded one, over freshly re-run aids. An aid whose
refresh failed (#837) is named in `not_refreshed` and its items sit out both sides: they are an
earlier run's. "objective" here means `unattended`.
"""

from pathlib import Path

from chitragupta.core import events, review
from chitragupta.core.review import _filed_reports
from chitragupta.core.review.agenda._sources import AID_NAMES, CLASS_AIDS, unverified_classes

_LEXICAL = ("exact", "skip-gram")


def load_baseline(path: str | Path) -> dict:
    """Refuses unreadable JSON and another aid's payload (`review.read_baseline`)."""
    return review.read_baseline(path, "agenda", "an agenda payload")


def not_refreshed(payload: dict) -> list[str]:
    """In `AID_NAMES` order. A payload with no refresh state names none: absence is not evidence of
    failure.
    """
    aids = (payload.get("sources") or {}).get("aids") or {}
    return [aid for aid in AID_NAMES if (aids.get(aid) or {}).get("refreshed") is False]


def refresh_errors(payload: dict) -> dict[str, str]:
    """In `AID_NAMES` order; empty for older payloads."""
    aids = (payload.get("sources") or {}).get("aids") or {}
    errors = {aid: (aids.get(aid) or {}).get("refresh_error") for aid in AID_NAMES}
    return {aid: error for aid, error in errors.items() if error}


def compare(
    new_items: list[dict],
    baseline_items: list[dict],
    accepted_ids: "set[str] | frozenset[str]" = frozenset(),
    unverified: "set[str] | frozenset[str]" = frozenset(),
    uncompared: "set[str] | frozenset[str]" = frozenset(),
) -> tuple[list[dict], list[dict], list[dict], list[dict], int, int]:
    """`(resolved, persisting, new, accepted, before, after)`. Matching is on the content-addressed
    `id` alone, so an edit above an item does not read as resolved-and-new. `before` and `after`
    count exactly as `Agenda.objective_class_count` does.
    """
    # `accepted_ids` keeps an accepted item from reading as resolved by set difference; one
    # genuinely gone still lands in `resolved`. Aids unrefreshed on either side leave both lists
    # first (#837): dropping only the new side would show progress nobody made.
    skipped = unverified_classes(unverified) | set(uncompared)
    new_items = [item for item in new_items if item["class"] not in skipped]
    baseline_items = [item for item in baseline_items if item["class"] not in skipped]
    new_ids = {item["id"] for item in new_items}
    baseline_ids = {item["id"] for item in baseline_items}
    resolved = [item for item in baseline_items if item["id"] not in new_ids | accepted_ids]
    accepted = [item for item in baseline_items if item["id"] in accepted_ids - new_ids]
    persisting = [item for item in new_items if item["id"] in baseline_ids]
    appeared = [item for item in new_items if item["id"] not in baseline_ids]

    before, after = _unattended(baseline_items), _unattended(new_items)
    return resolved, persisting, appeared, accepted, before, after


def _style(payload: dict) -> tuple[object, object] | None:
    style = (payload.get("sources") or {}).get("style")
    return (style.get("available"), style.get("partial")) if isinstance(style, dict) else None


_READER = "reader findings not compared: a read-through needs an agent"


def _read(payload: dict) -> bool:
    aids = (payload.get("sources") or {}).get("aids") or {}
    return bool((aids.get("reader") or {}).get("available"))


def uncompared(draft: Path, report: dict, baseline: dict) -> dict[str, str]:
    """`{class: why}` for classes no recheck can compare honestly; both sides drop them. Prose, when
    the style check ran a different rule set for the baseline (Vale on one side only); verbatim
    runs, when this scan's lexical tiers missed text, so a run can vanish unrepaired (#1602), or
    the baseline is another release series's, whose finding ids may differ; a reader's findings,
    with a read-through on file on either side, since no recheck can read the draft again.
    """
    reasons = {}
    then, now = _style(baseline), _style(report)
    if then is not None and now is not None and then != now:
        reasons["prose"] = (
            "prose not compared: the style check ran differently for the baseline than now "
            "(Vale on PATH for one only, or not at all), so its items are neither resolved nor new"
        )
    entries = (_filed_reports.filed(Path(draft), "verbatim") or {}).get("tiers_not_run")
    entries = entries if isinstance(entries, list) else []
    blind = [e for e in entries if isinstance(e, dict) and e.get("tier") in _LEXICAL]
    if blind:
        reasons["verbatim-run"] = f"verbatim-run not compared: {blind[0].get('reason')}"
    then_series = review.series(baseline.get("version"))
    if then_series and then_series != review.series(review.version()):
        reasons["verbatim-run"] = (
            f"verbatim-run not compared: the baseline was written by chitragupta "
            f"{baseline['version']}, whose scan reads words otherwise, so a run's id can change "
            "with no edit"
        )
    if _read(baseline) or _read(report):
        reasons |= {cls: _READER for cls, aid in CLASS_AIDS.items() if aid == "reader"}
    return reasons


def _unattended(items: list[dict]) -> int:
    """The one "objective" definition."""
    return sum(1 for item in items if item["unattended"])


def recheck_payload(
    draft: str | Path,
    baseline_path: str | Path,
    groups: tuple[list[dict], list[dict], list[dict], list[dict]],
    counts: tuple[int, int],
    refresh_failed: list[str],
    refresh_errors: "dict[str, str] | None" = None,
    *,
    command: str,
) -> dict:
    """The baseline's path is recorded, since a verdict needs its basis."""
    resolved, persisting, appeared, accepted = groups
    before, after = counts
    payload = review.envelope(Path(draft), "agenda", command)
    payload.update(
        {
            "view": "recheck",
            "baseline": str(baseline_path),
            "objective_before": before,
            "objective_after": after,
            "objective_delta": after - before,
            # Must be 0 to keep a repair: a total holds level when an edit swaps one finding for
            # another (#839).
            "objective_new": _unattended(appeared),
            "resolved": resolved,
            "persisting": persisting,
            "new": appeared,
            "accepted": accepted,
            # A driver must stop or surface these (#837).
            "not_refreshed": refresh_failed,
            # A map beside the list, so membership checks on `not_refreshed` keep matching.
            "refresh_errors": refresh_errors or {},
        }
    )
    return payload


def recheck(
    draft: str | Path, baseline_path: str | Path, report: dict, baseline: dict, command: str
) -> dict:
    # Suppressed ids come off the report just filed: without them an accepted item would read as
    # resolved. Only this run's failed refreshes are named.
    suppressed_ids = {row["id"] for row in report["accepted"] if row["suppressed"]}
    failed, errors = not_refreshed(report), refresh_errors(report)
    unverified = {*failed, *not_refreshed(baseline)}
    skipped = uncompared(draft, report, baseline)
    for why in dict.fromkeys(skipped.values()):
        events.emit(events.Notice(kind="notice", channel="note", text=why))
    resolved, persisting, appeared, accepted, before, after = compare(
        report["items"], baseline["items"], suppressed_ids, unverified, set(skipped)
    )
    groups, counts = (resolved, persisting, appeared, accepted), (before, after)
    return recheck_payload(draft, baseline_path, groups, counts, failed, errors, command=command)
