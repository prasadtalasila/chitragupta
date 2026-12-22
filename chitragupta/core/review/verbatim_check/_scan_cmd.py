"""`scan`'s builder, and the JSON payload it records."""

import time
from collections.abc import Sequence
from pathlib import Path
from typing import NotRequired

from chitragupta.core import config
from chitragupta.core import overlap_chroma, overlap_index
from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _sources_cards, _verbatim_cards, _verbatim_run
from chitragupta.core.review.verbatim_check import _lexical
from chitragupta.core.review.verbatim_check._scan import (
    TierNotRun,
    VerbatimFinding,
    published,
    scan_findings,
)
from chitragupta.core.review.verbatim_check._scan_render import render_scan_markdown


class VerbatimScanReport(review.AidEnvelope):
    min_run: int
    gap: int
    limit: int | None
    suppressed: int
    tiers_not_run: list[TierNotRun]
    corpus_key: str
    findings: list[VerbatimFinding]


class VerbatimScanShown(VerbatimScanReport):
    allowlist: str
    # Only with `--line`: that line's block's cards, never filed.
    cards: NotRequired[list[_verbatim_cards.VerbatimCard]]
    # Why that line has no card when the draft is copied text by design.
    note: NotRequired[str]
    line: NotRequired[int]


class VerbatimScanPayload(VerbatimScanShown, results.Noted):
    written: dict[str, str]


# Kept off stdout and the filed `.json`: the text reads them, and the
# document never carried them (#1280's J left them out).
NOT_YET_PRINTED = ("allowlist",)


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


INVOCATION = Invocation(
    "review verbatim scan",
    Positional("draft", kind="path"),
    Option("min_run", "--min-run", kind="int", default=overlap_index.DEFAULT_N, resolved=True),
    Option("gap", "--gap", kind="int", default=1, resolved=True),
    Option("limit", "--limit", kind="int"),
    Flag("write", "--write"),
    Flag("lexical", "--lexical"),
    Option("line", "--line", kind="int", recorded=False),
    Option("formats", "--formats", kind="csv", default=review.FORMATS, resolved=True),
    slow=True,
)


_EARLIER = {
    "tier": "embedding",
    "reason": (
        "the restatements are from an earlier run of the full scan, kept only where "
        "their exact words are still in the draft -- run the full scan to refresh them"
    ),
    "partial": True,
    "earlier": True,
}
_NEVER = {
    "tier": "embedding",
    "reason": (
        "the embedding tier did not run: this report was re-filed from the exact and "
        "skip-gram tiers alone, and no earlier full run was filed"
    ),
    "partial": False,
}


def _check_lexical(write: bool, **given: object) -> None:
    if not write:
        raise UsageRefused("--lexical needs --write: it re-files the filed report")
    named = [f"--{name.replace('_', '-')}" for name, value in given.items() if value is not None]
    if named:
        raise UsageRefused(
            f"--lexical takes no {', '.join(named)}: it re-files the filed report with "
            "that report's own floor and formats, and every finding"
        )


def _not_run(filed: dict | None, changed: int) -> list[dict]:
    """What the re-filed report says did not run: the filed reasons, kept,
    and, where tier 3 ran, a single entry that its findings are older, with
    how many every re-file since, this one's `changed` included, dropped."""
    if filed is None:
        return [_NEVER]
    entries = [e for e in _lexical.filed_not_run(filed) if not e.get("earlier")]
    if any(not e["partial"] for e in entries):
        return entries
    return entries + [_EARLIER | {"changed": _lexical.filed_changed(filed) + changed}]


# Findings, `min_run`, `gap`, suppressed, `not_run` and formats.
_Ran = tuple[list[dict], int, int, int, list[dict], Sequence[str]]


def _full(path: str, min_run: int | None, gap: int | None, formats: Sequence[str] | None) -> _Ran:
    gap = 1 if gap is None else gap
    findings, min_run, suppressed, not_run = scan_findings(path, min_run, gap)
    formats = review.FORMATS if formats is None else formats
    return findings, min_run, gap, suppressed, not_run, formats


def _refiled(path: str) -> _Ran:
    """The quick tiers run again, with the filed report's floor, and the
    filed embedding findings still true of the draft; never loads the
    embedder."""
    filed = _sources_cards.filed(Path(path), "verbatim")
    min_run = _lexical.filed_int(filed, "min_run", overlap_index.DEFAULT_N)
    gap = _lexical.filed_int(filed, "gap", 1)
    scanned = _lexical.scan(Path(path), min_run, gap)
    before = (filed or {}).get("findings")
    kept, changed = _lexical.kept_embedding(before if isinstance(before, list) else [], scanned)
    findings = scanned.findings + kept
    findings.sort(key=lambda f: (-f["span_words"], f["citekey"], f["start"]))
    formats = review.filed_formats(Path(path), "verbatim")
    return findings, min_run, gap, scanned.suppressed, _not_run(filed, changed), formats


def _shown_at(
    path: str, findings: list[dict], floor: tuple[int, int], line: int, filing: dict | None
) -> dict:
    """`line`'s cards: the scan's own findings against a second read of
    tiers 1 and 2, for the positions the cards need. `agenda --accept`
    reads the report this run is filing, else the one already filed."""
    note = _verbatim_cards.standing_note(Path(path))
    if note is not None:
        return {"note": note, "cards": [], "line": line}
    filed = filing or _sources_cards.filed(Path(path), "verbatim")
    scanned = _lexical.scan(Path(path), *floor)
    shown = [published(finding) for finding in findings]
    cards = _verbatim_cards.line_cards(Path(path), scanned, shown, filed, line)
    return {"cards": cards, "line": line}


@results.command(INVOCATION)
def build_verbatim_scan(
    draft: Path,
    *,
    min_run: int | None = None,
    gap: int | None = None,
    limit: int | None = None,
    formats: Sequence[str] | None = None,
    write: bool = False,
    lexical: bool = False,
    line: int | None = None,
    envelope: Envelope,
    notes: list[str],
) -> VerbatimScanPayload:
    """Run the scan; under `write`, file the Markdown report and the
    payload as its `.json` sibling, which later readers (`agenda`) need
    whether or not `--json` was passed. `lexical` re-files the quick half
    over the filed report, in the formats already filed. `line`: also the
    cards of the block holding it, shown but never filed."""
    path = str(review.reviewable(draft))
    if lexical:
        _check_lexical(write, min_run=min_run, gap=gap, limit=limit, formats=formats)
    started = time.monotonic()
    try:
        ran = _refiled(path) if lexical else _full(path, min_run, gap, formats)
    except ValueError as exc:
        # Unscannable as asked (`--min-run` below the index's n-gram size,
        # a malformed allowlist): a usage error, not a finding.
        raise UsageRefused(str(exc)) from exc
    every, min_run, gap, suppressed, not_run, formats = ran
    findings, command = every[:limit], envelope["command"]
    report = review.placed(
        envelope, scan_payload(path, findings, min_run, gap, limit, suppressed, command, not_run)
    )
    shown = VerbatimScanShown(**report, allowlist=config.VERBATIM_ALLOWLIST_PATH.name)
    if line is not None:
        at_line = _shown_at(path, every, (min_run, gap), line, report if write else None)
        shown = VerbatimScanShown(**{**shown, **at_line})
    review.show(shown)
    written = {}
    if write:
        body = render_scan_markdown(path, findings, min_run, limit, command, suppressed, not_run)
        written = review.file_report(Path(path), "verbatim", report, body, formats, notes)
        if not lexical and all(entry["partial"] for entry in not_run):
            _verbatim_run.record(Path(path), time.monotonic() - started)
    return VerbatimScanPayload(**shown, written=written)
