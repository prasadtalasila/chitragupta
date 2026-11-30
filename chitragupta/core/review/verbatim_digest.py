"""Verbatim digest report: how much of a digest is not the sources' own
words, and what every such sentence is (#991).

    python -m chitragupta.review digest <draft>
        split the digest into citation-terminated runs, find each in
        the source it cites, and list every sentence that is not
        verified source text. Leads with the unsupported fraction.

    python -m chitragupta.review digest <draft> --baseline <stem>.digest.json
        the same, then compare with an earlier run: resolved,
        persisting and new items, the counts and fractions before and
        after, and whether the unsupported text fell.

A digest is private study text in the papers' own words
(docs/VERBATIM-DIGEST.md), never a drafting source. Advisory: every
finding is `[surfaced]`, exit 0 whatever it finds. Runs match only
reading-ordered Docling passages: a `pdftotext` run can splice two
columns, so it is reported not checkable rather than compared. The
report is filed unconditionally because its `.json` is the next pass's
`--baseline`. Reads the ledger read-only (#843).
"""

import shlex
from collections.abc import Sequence
from pathlib import Path

from chitragupta.core.corpus import ledger
from chitragupta.core.draft import passages
from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import (
    _digest_match,
    _digest_recheck,
    _digest_render,
    _digest_repeat,
    _digest_runs,
)

AID = "digest"
DEFAULT_FORMATS = "md,tex,pdf"


class DigestReport(review.AidEnvelope):
    unsupported_fraction: float
    copied_fraction: float
    own_fraction: float
    unverifiable_fraction: float
    words_total: int
    words_flagged: int
    words_copied: int
    words_own: int
    words_unverifiable: int
    counts: dict[str, int]
    items: list[dict]
    spans: list[dict]
    unverifiable: list[dict]


class DigestPayload(DigestReport, results.Noted):
    written: dict[str, str]


class DigestRecheckReport(review.AidEnvelope):
    baseline: str
    resolved: list[dict]
    persisting: list[dict]
    new: list[dict]
    counts_before: dict[str, int]
    counts_after: dict[str, int]
    unsupported_before: float
    unsupported_after: float
    copied_before: float
    copied_after: float
    fell: bool


class DigestRecheckPayload(DigestRecheckReport, results.Noted):
    written: dict[str, str]


def build_report(draft: Path) -> tuple[_digest_match.Checked, list[dict]]:
    """Every run of `draft` checked, and the worklist rows for what failed,
    over one ledger connection and one passage lookup per citekey."""
    text = draft.read_text(encoding="utf-8")
    checked = _digest_match.Checked()
    cache: dict[str, tuple[list, str | None]] = {}
    with ledger.reading() as con:

        def lookup(citekey: str) -> tuple[list, str | None]:
            if citekey not in cache:
                cache[citekey] = passages.source_passages(con, citekey)
            return cache[citekey]

        shown = _digest_runs.shown_figures(text)
        for run in _digest_runs.runs(text):
            _digest_match.check_run(run, lookup, checked, shown)
    checked.findings += _digest_repeat.repeats(checked.spans)
    return checked, _digest_render.items(checked, text)


def _command(draft: Path, record_formats: str) -> str:
    """The bare invocation, even under `--baseline`: the filed `.json` is
    the next run's baseline, so it must name a regenerating command."""
    parts = ["python", "-m", "chitragupta.review", "digest", str(draft)]
    if record_formats != DEFAULT_FORMATS:
        parts += ["--formats", record_formats]
    return shlex.join(parts)


def _file(
    draft: Path, formats: Sequence[str], env: Envelope, notes: list[str]
) -> tuple[dict, dict[str, str]]:
    checked, rows = build_report(draft)
    command = env["command"]
    body = _digest_render.render_markdown(draft, command, checked, rows)
    payload = review.placed(env, _digest_render.payload(draft, command, checked, rows))
    return payload, review.file_report(draft, AID, payload, body, formats, notes)


# Filed whatever the output mode: its `.json` is the next pass's baseline.
# `record_formats` is `--formats` as typed, recorded in `command`.
@results.command("review digest", lambda a: _command(Path(a["draft"]), a["record_formats"]))
def build_digest(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    record_formats: str = DEFAULT_FORMATS,
    envelope: Envelope,
    notes: list[str],
) -> DigestPayload:
    draft_path = review.reviewable(draft)
    payload, written = _file(draft_path, formats, envelope, notes)
    review.show(payload)
    return DigestPayload(**payload, written=written)


# The draft is checked first (exit 1), then the baseline (exit 2) before
# anything is computed, the order `agenda` keeps. The filed report records
# the bare command, which regenerates it.
@results.command(
    "review digest",
    lambda a: _digest_recheck.recheck_command(Path(a["draft"]), a["baseline"]),
)
def build_digest_recheck(
    draft: Path,
    baseline: str | Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    record_formats: str = DEFAULT_FORMATS,
    envelope: Envelope,
    notes: list[str],
) -> DigestRecheckPayload:
    draft_path = review.reviewable(draft)
    try:
        loaded = _digest_recheck.load_baseline(baseline)
    except ValueError as exc:
        raise UsageRefused(str(exc)) from exc
    filed: Envelope = {**envelope, "command": _command(draft_path, record_formats)}
    payload, written = _file(draft_path, formats, filed, notes)
    comparison = _digest_recheck.compare(payload, loaded)
    recheck = review.placed(
        envelope, _digest_recheck.recheck_payload(draft_path, baseline, comparison)
    )
    review.show(recheck)
    return DigestRecheckPayload(**recheck, written=written)
