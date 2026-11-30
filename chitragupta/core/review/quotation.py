"""Quotation-integrity report: does each quoted span actually appear in
the source it is attributed to?

A quote attributed to a source that lacks it is the fabricated-citekey
failure with a real citekey, which `citation_gate.py` cannot see. It
checks exactly what the evidence sidecar publishes, via
`evidence_appendix.quoted_spans` (cited keys only, `quote:` only, each
quote numbered in its block, #1174), so the two never disagree.

The page is derived, not a contract field (plans/c3-quotation-integrity.md).
**Three outcomes**: `found`, `absent`, and `unverifiable` where only
`pdftotext -layout` text exists, whose spliced columns would make a
correct quote look absent. That third outcome is why this can never be a
gate (docs/ARCHITECTURE.md's Layer 4). The report also says which
`UNIVERSES` it checked (#838), so checking nothing never reads as clean.
A review aid, never a gate, no write lock.

Usage:
    python -m chitragupta.review quotation <draft.md>
    python -m chitragupta.review quotation <draft.md> --json --write
"""

import shlex
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft import citation_gate, passages
from chitragupta.core import evidence_appendix
from chitragupta.core.corpus import ledger
from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.draft.dossier import DossierError, dossier_dir
from chitragupta.core.review import _quotation_render
from chitragupta.core.review._quotation_match import Checked, check_one


# What `build_report` could see (#838); only "checked" is a clean bill.
# agenda/_render.py's `_QUOTATION_UNIVERSE_NOTES` is pinned against it.
UNIVERSES = ("no-dossier", "no-quotes", "checked")


class QuotationQuote(TypedDict):
    id: str
    citekey: str
    verdict: str
    tier: str | None
    pages: list[int]
    reason: str | None
    index: int
    of: int


class QuotationFinding(TypedDict):
    id: str
    citekey: str
    quote: str
    near_miss_page: int | None
    near_miss_score: float
    index: int
    of: int


class QuotationReport(review.AidEnvelope):
    universe: str
    quotes_total: int
    found: int
    absent: int
    unverifiable: int
    quotes: list[QuotationQuote]
    findings: list[QuotationFinding]


class QuotationPayload(QuotationReport, results.Noted):
    written: dict[str, str]


@dataclass
class Report:
    draft: Path
    checked: list[Checked]
    universe: str

    def of(self, verdict: str) -> list[Checked]:
        return [c for c in self.checked if c.verdict == verdict]


def build_report(draft: Path) -> Report:
    """Every published quote in `draft`'s dossier, checked, over one
    ledger connection."""
    draft = Path(draft)
    try:
        directory = dossier_dir(draft)
    except DossierError:
        # Under content/ but not content/drafts/ (#496): like every sibling
        # aid, an empty report rather than a raise.
        return Report(draft, [], "no-dossier")
    if not directory.is_dir():
        # `dossier_dir` does not check existence; agenda agrees (#838).
        return Report(draft, [], "no-dossier")
    text = draft.read_text(encoding="utf-8")
    spans = evidence_appendix.quoted_spans(text, directory, latex=citation_gate.is_latex(draft))
    if not spans:
        return Report(draft, [], "no-quotes")
    checked = []
    with ledger.reading() as con:
        for citekey, quotes in spans.items():
            # Once per source, not per quote: a digest may carry many.
            found, reason = passages.source_passages(con, citekey)
            for index, quote in enumerate(quotes, start=1):
                one = check_one(citekey, quote, found, reason)
                one.index, one.of = index, len(quotes)
                checked.append(one)
    return Report(draft, checked, "checked")


def findings(report: Report) -> list[QuotationFinding]:
    """One object per `absent` quote -- never per `unverifiable` one --
    worst near-miss first."""
    found = [
        {
            "id": _quotation_render.finding_id(c.citekey, c.quote),
            "citekey": c.citekey,
            "quote": c.quote,
            "near_miss_page": c.near_miss_page,
            "near_miss_score": c.near_miss_score,
            "index": c.index,
            "of": c.of,
        }
        for c in report.of("absent")
    ]
    return sorted(found, key=lambda f: (f["near_miss_score"], f["citekey"]))


def _command(draft: Path, as_json: bool, write: bool) -> str:
    """The invocation recorded in the Markdown header and JSON envelope."""
    parts = ["python", "-m", "chitragupta.review", "quotation", str(draft)]
    if as_json:
        parts += ["--json"]
    if write:
        parts += ["--write"]
    return shlex.join(parts)


# `record_json` and `write` are recorded in `command` until #1275 makes it canonical.
@results.command(
    "review quotation", lambda a: _command(Path(a["draft"]), a["record_json"], a["write"])
)
def build_quotation(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    record_json: bool = False,
    write: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> QuotationPayload:
    draft_path = review.reviewable(draft)
    report = build_report(draft_path)
    payload = review.placed(
        envelope,
        _quotation_render.quotation_payload(report, envelope["command"], findings(report)),
    )
    written = review.show_then_file(
        draft_path,
        "quotation",
        payload,
        lambda: _quotation_render.render_markdown(payload),
        formats,
        filing=write,
        notes=notes,
    )
    return QuotationPayload(**payload, written=written)
