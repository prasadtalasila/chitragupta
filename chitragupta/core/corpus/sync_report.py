"""A sync run's report: the up-front bibliography-quality warnings,
emitted, and the one-line summary, a function of the payload that both
the log and `cli/` print. No ledger writes (#441).
"""

from chitragupta.core import events
from chitragupta.core.corpus import bib_reader, dedup


def preflight_warnings(references) -> None:
    """The two bibliography-quality warnings a sync leads with."""
    incomplete = [r for r in references if not r.authors]
    if incomplete:
        events.report(
            f"  WARNING: {len(incomplete)} item(s) have no author metadata in the bib file "
            f"(likely a page saved as 'webpage' rather than proper item type) -- "
            f"citing them will produce a low-quality reference:"
        )
        for ref in incomplete:
            events.report(f"    {ref.citekey}: {ref.title[:80]!r}")
        events.report(
            "  Fix the item type/metadata in your reference manager, re-export, and re-run sync."
        )

    duplicate_groups = dedup.find_duplicates(references)
    if duplicate_groups:
        events.report(
            f"  WARNING: {len(duplicate_groups)} possible duplicate group(s) -- same DOI or "
            f"near-identical title under different citekeys. A shared title doesn't always "
            f"mean the same source (e.g. a blog post and a webinar about the same named "
            f"report) -- check by hand before merging or removing either citekey:"
        )
        for group in duplicate_groups:
            citekeys = " / ".join(ref.citekey for ref in group)
            events.report(f"    {citekeys}: {group[0].title[:80]!r}")


def summary_line(payload) -> str:
    """The one-line run summary `sync.sync_verdict` has to agree with."""
    summary = (
        f"Sync complete: {payload['parsed']} parsed, {payload['skipped']} unchanged, "
        f"{payload['no_pdf']} without a PDF attachment, {payload['failed']} failed, "
        f"{payload['stale_count']} {payload['stale_label']}."
    )
    kinds = payload["failures"]
    # A deterministic failure is not retried but keeps every later run
    # exiting nonzero, so say what it is and what to do.
    if kinds["deterministic"]:
        # "Fix or remove the PDF" is wrong for a timeout, so defer to the
        # per-cause WARNING below whenever this run produced one.
        remedy = (
            "see the WARNING below for the fix, or re-run with --reparse"
            if payload["timed_out"]
            else "fix or remove the PDF, or re-run with --reparse"
        )
        summary += f" {kinds['deterministic']} needs attention (will not be retried -- {remedy})."
    if kinds["transient"]:
        summary += f" {kinds['transient']} will be retried next run."
    if payload["backend_unavailable"]:
        summary += f" {payload['backend_unavailable']} skipped ({payload['parser']} unavailable)."
    # Each makes the run exit EXIT_BIB_INTEGRITY (issue 841), so it is
    # named on the last line, where a reader looks for why.
    if payload["bib_problems"]:
        summary += (
            f" Bib file: {bib_reader.listed(payload['bib_problems'])} -- see the WARNING above."
        )
    # Skipped when nothing was parsed, where "0 pages/s" means nothing.
    # `workers` and the backend ride along, as a bare rate has no tuning value.
    pages, elapsed = payload["total_pages"], payload["parse_elapsed"]
    if payload["parsed"] and elapsed > 0:
        summary += (
            f" {pages} page(s) parsed in {elapsed:.1f}s ({pages / elapsed:.2f} pages/s, "
            f"{payload['workers']} worker(s), {payload['parser']})."
        )
    return summary
