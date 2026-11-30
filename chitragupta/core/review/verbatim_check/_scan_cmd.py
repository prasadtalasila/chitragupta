"""`scan`'s builder, and the command and JSON payload it records."""

import shlex
from collections.abc import Sequence
from pathlib import Path

from chitragupta.core import config
from chitragupta.core import overlap_chroma, overlap_index
from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review.verbatim_check._scan import published, scan_findings
from chitragupta.core.review.verbatim_check._scan_render import render_scan_markdown


class VerbatimScanReport(review.AidEnvelope):
    min_run: int
    gap: int
    limit: int | None
    suppressed: int
    tiers_not_run: list[dict]
    corpus_key: str
    findings: list[dict]


class VerbatimScanShown(VerbatimScanReport):
    allowlist: str


class VerbatimScanPayload(VerbatimScanShown, results.Noted):
    written: dict[str, str]


# Kept off stdout and the filed `.json`: the text reads them, and the
# document never carried them (#1280's J left them out).
NOT_YET_PRINTED = ("allowlist",)


def scan_command(
    draft: str | Path, min_run: int, gap: int, limit: int | None, write: bool, as_json: bool
) -> str:
    """The invocation recorded in the Markdown header and JSON envelope.

    Every flag that changes what is reported, `--limit` and `--write`
    included. `--formats` only selects renders, and the allowlist is
    per-host config, recorded separately (`suppressed`, the header).
    """
    command = [
        "python",
        "-m",
        "chitragupta.review",
        "verbatim",
        "scan",
        str(draft),
        "--min-run",
        str(min_run),
        "--gap",
        str(gap),
    ]
    if limit is not None:
        command += ["--limit", str(limit)]
    if write:
        command += ["--write"]
    if as_json:
        command += ["--json"]
    return shlex.join(command)


def scan_payload(
    draft: str | Path,
    findings: list[dict],
    min_run: int,
    gap: int,
    limit: int | None,
    suppressed: int,
    command: str,
    not_run: list[dict] | None = None,
) -> dict:
    """The same findings as data: `review.envelope`'s provenance, the
    floor flags, the allowlist's suppressed count, one object per finding.

    A serialisation of `scan_findings`' list, never a second computation;
    `severity` is derived by `_bucket`. `start`, `fragment` and `context`
    index the normalised word stream and locate a run for a *reader*;
    `line`, `char_start`, `char_end` and `draft_text` index the draft as
    written for an *editor* (#129): `draft[char_start:char_end] ==
    draft_text`, first word's first character to last word's last, so
    trailing punctuation stays outside a substituted rewrite. `id` serves
    `recheck`. `cites_source`/`quoted` are booleans so callers stop
    matching display text.
    """
    payload = review.envelope(Path(draft), "verbatim", command)
    payload.update(
        {
            "min_run": min_run,
            "gap": gap,
            "limit": limit,
            "suppressed": suppressed,
            # Tiers that did not (fully) run, so a checked draft is
            # distinguishable from an unchecked one. Additive: baselines
            # ignore keys outside `_BASELINE_FIELDS`.
            "tiers_not_run": not_run or [],
            # Tier 3's collection name now, recorded even when it did not
            # run, so `recheck` can warn of a model rebuild (#500).
            "corpus_key": overlap_chroma.corpus_key(),
            "findings": [published(f) for f in findings],
        }
    )
    return payload


def _recorded(arguments) -> str:
    min_run = arguments["min_run"]
    return scan_command(
        Path(arguments["draft"]),
        overlap_index.DEFAULT_N if min_run is None else min_run,
        arguments["gap"],
        arguments["limit"],
        arguments["write"],
        arguments["record_json"],
    )


# `record_json` and `write` are recorded in `command` until #1275 makes it canonical.
@results.command("review verbatim scan", _recorded)
def build_verbatim_scan(
    draft: Path,
    *,
    min_run: int | None = None,
    gap: int = 1,
    limit: int | None = None,
    formats: Sequence[str] = review.FORMATS,
    record_json: bool = False,
    write: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> VerbatimScanPayload:
    """Run the scan; under `write`, file the Markdown report and the
    payload as its `.json` sibling, which later readers (`agenda`) need
    whether or not `--json` was passed."""
    path = str(review.reviewable(draft))
    try:
        findings, min_run, suppressed, not_run = scan_findings(path, min_run, gap, limit)
    except ValueError as exc:
        # Unscannable as asked (`--min-run` below the index's n-gram size,
        # a malformed allowlist): a usage error, not a finding.
        raise UsageRefused(str(exc)) from exc
    command = envelope["command"]
    report = review.placed(
        envelope, scan_payload(path, findings, min_run, gap, limit, suppressed, command, not_run)
    )
    shown = VerbatimScanShown(**report, allowlist=config.VERBATIM_ALLOWLIST_PATH.name)
    review.show(shown)
    written = {}
    if write:
        body = render_scan_markdown(path, findings, min_run, limit, command, suppressed, not_run)
        written = review.file_report(Path(path), "verbatim", report, body, formats, notes)
    return VerbatimScanPayload(**shown, written=written)
