"""Citation provenance report: for each citation in a draft, what in the
cited source supports it, and where.

`citation_gate` answers "is this citekey real?" exactly; this answers
"does the cited paper say this?", which a drifted claim with a real
citekey passes. Not a gate: lexical matching cannot tell "the source
doesn't say this" from "it says it in other words", and a check blocking
on that would train people to work around it. Passages come from
`chitragupta/core/draft/passages.py`'s ladder, which also decides when a source
reports a page rather than a quotation. Stdlib only.

Usage:
    python -m chitragupta.review provenance content/drafts/<slug>.md
    python -m chitragupta.review provenance <draft.md> --formats md,tex,pdf
"""

import shlex
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft import citation_gate
from chitragupta.core.corpus import ledger
from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.draft.passages import Passage, distinctive, source_passages
from chitragupta.core.review import _blocks, _citation_provenance_render, _claim_sentence


class ProvenancePassage(TypedDict):
    page: int | None
    quotable: bool
    text: str | None


class ProvenanceFinding(TypedDict):
    id: str
    line: int
    citekey: str
    claim: str
    score: float
    band: str
    passage: ProvenancePassage | None
    note: str | None


class ProvenanceReport(review.AidEnvelope):
    unreadable: dict[str, str]
    findings: list[ProvenanceFinding]


class ProvenancePayload(ProvenanceReport, results.Noted):
    written: dict[str, str]


@dataclass
class Finding:
    line: int
    citekey: str
    claim: str
    score: float
    passage: Passage | None = None
    note: str | None = None


@dataclass
class Report:
    draft: Path
    findings: list[Finding] = field(default_factory=list)
    unreadable: dict[str, str] = field(default_factory=dict)


def claims(draft_text: str, *, latex: bool = False) -> list[tuple[int, str, str]]:
    """(line number, citekey, the text carrying it) for every citation.

    The text is the citing sentence, table row, list item or heading: the
    block (`_blocks.spans`), then the sentence in it
    (`_claim_sentence.sentence_around`). The raw line was tried and yields
    fragments, since drafts are hard-wrapped; the whole paragraph was
    tried and scores all its citations identically.
    """
    lines = draft_text.splitlines()
    spans = _blocks.spans(lines)
    out = []
    for line_no, citekey in citation_gate.extract_citekeys(draft_text, latex=latex):
        block = next(
            (text for start, end, text in spans if start <= line_no <= end),
            lines[line_no - 1] if 0 < line_no <= len(lines) else "",
        )
        out.append((line_no, citekey, _claim_sentence.sentence_around(block, citekey)))
    return out


def score_claim(claim: str, passages: list[Passage]) -> tuple[float, Passage | None]:
    """Best lexical-overlap score over `passages`, and the passage that
    achieved it. Overlap rather than verbatim n-grams: a correct paraphrase
    keeps its content words but scores zero on `verbatim_check`'s exact
    runs, and paraphrase is the normal case.
    """
    wanted = distinctive(claim)
    if not wanted or not passages:
        return 0.0, None
    best_score, best = 0.0, None
    for passage in passages:
        hits = len(wanted & passage.words)
        score = hits / len(wanted)
        if score > best_score:
            best_score, best = score, passage
    return best_score, best


def build_report(draft_path: Path) -> Report:
    text = draft_path.read_text(encoding="utf-8")
    # The path, not `.name`: two topics' `survey.md` would otherwise share
    # a header, and the recorded command would not re-run.
    report = Report(draft=Path(draft_path))
    with ledger.reading() as con:
        cache: dict[str, list[Passage]] = {}
        for line_no, citekey, claim in claims(text, latex=citation_gate.is_latex(draft_path)):
            if citekey not in cache:
                passages, reason = source_passages(con, citekey)
                cache[citekey] = passages
                if reason:
                    report.unreadable[citekey] = reason
            score, passage = score_claim(claim, cache[citekey])
            note = report.unreadable.get(citekey)
            report.findings.append(
                Finding(
                    line=line_no,
                    citekey=citekey,
                    claim=claim,
                    score=score,
                    passage=passage,
                    note=note,
                )
            )
    # Worst first, so the report opens on what deserves attention.
    report.findings.sort(key=lambda f: (f.score, f.line))
    return report


def _command(draft_path: Path, as_json: bool) -> str:
    """The invocation recorded in the JSON envelope; `--formats` is left
    out, as it changes nothing in the payload.
    """
    parts = ["python", "-m", "chitragupta.review", "provenance", str(draft_path)]
    if as_json:
        parts += ["--json"]
    return shlex.join(parts)


# Shared with `build_provenance` (#515/m-90), which passes its already-built `report`
# to avoid walking every source twice. It must be `build_report(draft_path)`
# for this same draft, built now: a foreign one would file a report on the
# wrong draft, the very shape this aid exists to catch.
def write_report(
    draft_path: Path, formats: list[str], report: "dict | None" = None
) -> dict[str, Path]:
    """Writes the report and returns {format: path} for what succeeded."""
    return review.write(
        draft_path,
        "provenance",
        _citation_provenance_render.render_markdown(
            build_report(draft_path) if report is None else report
        ),
        formats,
    )


# The `.md` and `.json` are filed whatever the output mode; `record_json`
# is recorded in `command` until #1275 makes it canonical.
@results.command("review provenance", lambda a: _command(Path(a["draft"]), a["record_json"]))
def build_provenance(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    record_json: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> ProvenancePayload:
    draft_path = review.reviewable(draft)
    report = build_report(draft_path)
    written = write_report(draft_path, list(formats), report)
    payload = review.placed(
        envelope, _citation_provenance_render.provenance_payload(report, envelope["command"])
    )
    written["json"] = review.write_json(draft_path, "provenance", results.noted(payload, notes))
    review.show(payload)
    return ProvenancePayload(**payload, written={fmt: str(path) for fmt, path in written.items()})
