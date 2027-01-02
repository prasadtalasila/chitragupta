"""Whether each quoted span appears in the source it is attributed to. Checks exactly what the
evidence sidecar publishes, via `evidence_appendix.quoted_spans`, so the two never disagree; and the
draft's own quotations, against the keys their sentence cites. Never a gate, no write lock.

`unverifiable` is its own outcome: where only `pdftotext -layout` text exists, spliced columns would
make a correct quote look absent. A digest's prose is skipped: `review digest` checks it. A prose
quotation equal to a dossier `quote:` of one of its keys is checked once, so one error is one
finding.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft import citation_gate
from chitragupta.core.corpus import passages
from chitragupta.core.draft import evidence_appendix
from chitragupta.core.corpus import ledger
from chitragupta.core import report_staging, results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.draft.dossier import DossierError, dossier_dir
from chitragupta.core.review import _quotation_prose, _quotation_render, _units
from chitragupta.core.review._quotation_match import Checked, check_one


# Only "checked" is a clean bill (#838). agenda/_render.py's `_QUOTATION_UNIVERSE_NOTES` is pinned
# against it.
UNIVERSES = ("no-dossier", "no-quotes", "checked")
PROSE_UNIVERSES = ("no-prose-quotes", "checked", "digest")


class QuotationQuote(TypedDict):
    id: str
    citekey: str
    verdict: str
    tier: str | None
    pages: list[int]
    reason: str | None
    index: int
    of: int
    origin: str


class QuotationFinding(TypedDict):
    id: str
    citekey: str
    quote: str
    near_miss_page: int | None
    near_miss_score: float
    index: int
    of: int
    origin: str


class QuotationReport(review.AidEnvelope):
    universe: str
    prose_universe: str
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
    prose_universe: str = "no-prose-quotes"

    def of(self, verdict: str) -> list[Checked]:
        return [c for c in self.checked if c.verdict == verdict]


def _dossier_spans(draft: Path, text: str, latex: bool) -> tuple[str, dict[str, list[str]]]:
    try:
        directory = dossier_dir(draft)
    except DossierError:
        # Under content/ but not content/drafts/: an empty report rather than a raise.
        return "no-dossier", {}
    if not directory.is_dir():
        # `dossier_dir` does not check existence.
        return "no-dossier", {}
    spans = evidence_appendix.quoted_spans(text, directory, latex=latex)
    return ("checked" if spans else "no-quotes"), spans


def _prose_quotes(
    draft: Path, text: str, latex: bool, spans: dict[str, list[str]]
) -> tuple[str, list[tuple[str, tuple[str, ...]]]]:
    """Minus any quotation a dossier `quote:` of one of its keys already checks."""
    if _units.genre_of(draft) == "digest":
        return "digest", []
    found = _quotation_prose.prose_quotes(text, latex)
    if not found:
        return "no-prose-quotes", []
    dossier = {
        (key, _quotation_prose.normalised(quote))
        for key, quotes in spans.items()
        for quote in quotes
    }
    kept = [
        (quote, keys)
        for quote, keys in found
        if not any((key, _quotation_prose.normalised(quote)) in dossier for key in keys)
    ]
    return "checked", kept


def build_report(draft: Path) -> Report:
    draft = Path(draft)
    text = draft.read_text(encoding="utf-8")
    latex = citation_gate.is_latex(draft)
    universe, spans = _dossier_spans(draft, text, latex)
    prose_universe, prose = _prose_quotes(draft, text, latex, spans)
    if not spans and not prose:
        return Report(draft, [], universe, prose_universe)
    checked = []
    sources: dict[str, tuple] = {}
    with ledger.reading() as con:

        def source(citekey: str) -> tuple:
            if citekey not in sources:
                sources[citekey] = passages.source_passages(con, citekey)
            return sources[citekey]

        for citekey, quotes in spans.items():
            for index, quote in enumerate(quotes, start=1):
                one = check_one(citekey, quote, *source(citekey))
                one.index, one.of = index, len(quotes)
                checked.append(one)
        for quote, keys in prose:
            one = _quotation_prose.combine([check_one(key, quote, *source(key)) for key in keys])
            one.origin = "prose"
            checked.append(one)
    return Report(draft, checked, universe, prose_universe)


def findings(report: Report) -> list[QuotationFinding]:
    """Never one per `unverifiable` quote. Worst near-miss first."""
    found = [
        {
            "id": _quotation_render.finding_id(c.citekey, c.quote),
            "citekey": c.citekey,
            "quote": c.quote,
            "near_miss_page": c.near_miss_page,
            "near_miss_score": c.near_miss_score,
            "index": c.index,
            "of": c.of,
            "origin": c.origin,
        }
        for c in report.of("absent")
    ]
    return sorted(found, key=lambda f: (f["near_miss_score"], f["citekey"]))


INVOCATION = Invocation(
    "review quotation",
    Positional("draft", kind="path"),
    Flag("write", "--write"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
)


@results.command(INVOCATION)
@report_staging.files_a_report
def build_quotation(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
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
