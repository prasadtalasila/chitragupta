"""How much of a verbatim digest is not the sources' own words, and what every such sentence is. A
digest is private study text, never a drafting source (docs/VERBATIM-DIGEST.md). Advisory: every
finding is `[surfaced]`, exit 0 whatever it finds. Runs match only reading-ordered Docling passages:
a `pdftotext` run can splice two columns, so it is reported not checkable.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from chitragupta.core.corpus import ledger
from chitragupta.core.corpus import passages
from chitragupta.core import report_staging, results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.policy import guard
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review.verbatim_digest._match import CLASSES
from chitragupta.core.review.verbatim_digest._model import (
    BaselineDigestItem,
    DigestItem,
    SpanEntry,
    UnverifiableEntry,
)
from chitragupta.core.review.verbatim_digest import _match, _recheck, _render, _repeat, _runs
from chitragupta.core.review.verbatim_digest._render import excerpt

AID = "digest"


class DigestReport(review.AidEnvelope):
    view: Literal["report"]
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
    items: list[DigestItem]
    spans: list[SpanEntry]
    unverifiable: list[UnverifiableEntry]


class DigestPayload(DigestReport, results.Noted):
    written: dict[str, str]


class DigestRecheckReport(review.AidEnvelope):
    view: Literal["recheck"]
    baseline: str
    resolved: list[BaselineDigestItem]
    persisting: list[DigestItem]
    new: list[DigestItem]
    counts_before: dict[str, int]
    counts_after: dict[str, int]
    unsupported_before: float
    unsupported_after: float
    copied_before: float
    copied_after: float
    fell: bool


class DigestRecheckPayload(DigestRecheckReport, results.Noted):
    written: dict[str, str]


def build_report(draft: Path) -> tuple[_match.Checked, list[dict]]:
    """One passage lookup per citekey, over one ledger connection."""
    text = draft.read_text(encoding="utf-8")
    checked = _match.Checked()
    cache: dict[str, tuple[list, str | None]] = {}
    with ledger.reading() as con:

        def lookup(citekey: str) -> tuple[list, str | None]:
            if citekey not in cache:
                cache[citekey] = passages.source_passages(con, citekey)
            return cache[citekey]

        shown = _runs.shown_figures(text)
        for run in _runs.runs(text):
            _match.check_run(run, lookup, checked, shown)
    checked.findings += _repeat.repeats(checked.spans)
    return checked, _render.items(checked, text)


def _file(
    draft: Path, formats: Sequence[str], env: Envelope, notes: list[str]
) -> tuple[dict, dict[str, str]]:
    checked, rows = build_report(draft)
    command = env["command"]
    body = _render.render_markdown(draft, command, checked, rows)
    payload = review.placed(env, _render.payload(draft, command, checked, rows))
    if not guard.files():
        return payload, {}
    return payload, review.file_report(draft, AID, payload, body, formats, notes)


# `--baseline` names the comparison, never the filed report, which the next pass reads as its
# baseline.
INVOCATION = Invocation(
    "review digest",
    Positional("draft", kind="path"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
    Option("baseline", "--baseline", kind="path"),
)


# Filed whatever the output mode: its `.json` is the next pass's baseline.
@results.command(INVOCATION)
@report_staging.files_a_report
def build_digest(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    envelope: Envelope,
    notes: list[str],
) -> DigestPayload:
    draft_path = review.reviewable(draft)
    payload, written = _file(draft_path, formats, envelope, notes)
    review.show(payload)
    return DigestPayload(**payload, written=written)


# The draft is checked first (exit 1), then the baseline (exit 2) before anything is computed. The
# filed report records the bare command, which regenerates it.
@results.command(INVOCATION)
@report_staging.files_a_report
def build_digest_recheck(
    draft: Path,
    baseline: str | Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    envelope: Envelope,
    notes: list[str],
) -> DigestRecheckPayload:
    draft_path = review.reviewable(draft)
    try:
        loaded = _recheck.load_baseline(baseline)
    except ValueError as exc:
        raise UsageRefused(str(exc)) from exc
    regenerating = INVOCATION.command({"draft": draft, "formats": formats})
    filed: Envelope = {**envelope, "command": regenerating}
    payload, written = _file(draft_path, formats, filed, notes)
    comparison = _recheck.compare(payload, loaded)
    compared = _recheck.recheck_payload(
        draft_path, baseline, comparison, command=envelope["command"]
    )
    recheck = review.placed(envelope, compared)
    review.show(recheck)
    return DigestRecheckPayload(**recheck, written=written)
