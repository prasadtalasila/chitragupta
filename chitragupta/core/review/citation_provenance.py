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

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NotRequired, TypedDict

from chitragupta.core.draft import citation_gate
from chitragupta.core.corpus import ledger
from chitragupta.core import config, events, results, review
from chitragupta.core.envelope import Envelope, envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.policy import guard
from chitragupta.core.draft.passages import Passage, distinctive, source_passages
from chitragupta.core.review import (
    _blocks,
    _citation_provenance_render,
    _claim_sentence,
    _sources_cards,
)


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
    # Only with `--line`: that line's Source cards, never filed.
    cards: NotRequired[list[_sources_cards.SourceCard]]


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


def _passages(report: Report, con, cache: dict, citekey: str) -> list[Passage]:
    if citekey not in cache:
        passages, reason = source_passages(con, citekey)
        cache[citekey] = passages
        if reason:
            report.unreadable[citekey] = reason
    return cache[citekey]


def _reused(filed: dict, line_no: int, citekey: str, claim: str, passages: list) -> Finding | None:
    """The filed finding for an unchanged sentence, at its line now; None
    unless it quoted a passage the paper still holds and carries no note,
    since anything else may score differently now."""
    shown, score = filed.get("passage"), filed.get("score")
    text = shown.get("text") if isinstance(shown, dict) else None
    if filed.get("note") is not None or isinstance(score, bool):
        return None
    if not isinstance(score, (int, float)) or not any(p.text == text for p in passages if text):
        return None
    passage = Passage(shown.get("page"), set(), text=text)
    return Finding(line=line_no, citekey=citekey, claim=claim, score=score, passage=passage)


def build_report(draft_path: Path, known: "dict[str, dict] | None" = None) -> Report:
    """`known`: filed findings by id, reused for each sentence still in
    the draft instead of scoring it again."""
    text = draft_path.read_text(encoding="utf-8")
    # The path, not `.name`: two topics' `survey.md` would otherwise share
    # a header, and the recorded command would not re-run.
    report = Report(draft=Path(draft_path))
    with ledger.reading() as con:
        cache: dict[str, list[Passage]] = {}
        for line_no, citekey, claim in claims(text, latex=citation_gate.is_latex(draft_path)):
            found = _passages(report, con, cache, citekey)
            filed = (known or {}).get(_citation_provenance_render.finding_id(citekey, claim))
            reused = None if filed is None else _reused(filed, line_no, citekey, claim, found)
            if reused is None:
                score, passage = score_claim(claim, found)
                reused = Finding(line_no, citekey, claim, score, passage)
                reused.note = report.unreadable.get(citekey)
            report.findings.append(reused)
    # Worst first, so the report opens on what deserves attention.
    report.findings.sort(key=lambda f: (f.score, f.line))
    return report


INVOCATION = Invocation(
    "review provenance",
    Positional("draft", kind="path"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
    Option("line", "--line", kind="int", recorded=False),
    Flag("recheck", "--recheck"),
)


# Shared with `build_provenance` (#515/m-90), which passes its already-built `report`
# to avoid walking every source twice. It must be `build_report(draft_path)`
# for this same draft, built now: a foreign one would file a report on the
# wrong draft, the very shape this aid exists to catch.
def write_report(
    draft_path: Path, formats: list[str], report: "dict | None" = None
) -> dict[str, Path]:
    """Writes the report and returns {format: path} for what succeeded."""
    command = INVOCATION.command({"draft": draft_path, "formats": formats})
    return review.write(
        draft_path,
        "provenance",
        _citation_provenance_render.render_markdown(
            build_report(draft_path) if report is None else report, command
        ),
        formats,
    )


# The `.md` and `.json` are filed whatever the output mode.
@results.command(INVOCATION)
def build_provenance(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    line: int | None = None,
    recheck: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> ProvenancePayload:
    """`recheck`: score only the sentences the filed report lacks, and file
    it again in the formats it already has."""
    draft_path = review.reviewable(draft)
    known = _known(_sources_cards.filed(draft_path, "provenance")) if recheck else None
    report = build_report(draft_path, known)
    payload = review.placed(
        envelope, _citation_provenance_render.provenance_payload(report, envelope["command"])
    )
    written: dict[str, Path] = {}
    if guard.files() and recheck:
        written = _refiled(draft_path, report)
    elif guard.files():
        written = write_report(draft_path, list(formats), report)
        written["json"] = review.write_json(draft_path, "provenance", results.noted(payload, notes))
    if line is not None:
        payload["cards"] = _line_cards(draft_path, payload["findings"], line)
    review.show(payload)
    return ProvenancePayload(**payload, written={fmt: str(path) for fmt, path in written.items()})


def _line_cards(draft_path: Path, findings: list[dict], line: int) -> list:
    """The Source cards of every citation whose block holds `line`, from
    this run's findings rather than the filed report, which a read-only
    run leaves as it was."""
    text = draft_path.read_text(encoding="utf-8")
    found = claims(text, latex=citation_gate.is_latex(draft_path))
    cards, _ = _sources_cards.cards(draft_path, found, findings, config.REVIEW_CHECK_COUNT)
    blocks = [(start, end) for start, end, _ in _blocks.spans(text.splitlines())]
    near = {
        cited for start, end in blocks if start <= line <= end for cited in range(start, end + 1)
    }
    return [card for card in cards if card["line"] in (near or {line})]


def _known(filed: dict | None) -> dict[str, dict] | None:
    if filed is None:
        return None
    found = filed.get("findings")
    rows = found if isinstance(found, list) else []
    return {row["id"]: row for row in rows if isinstance(row, dict) and "id" in row}


def _refiled(draft_path: Path, report: Report) -> dict[str, Path]:
    """The `.md`, each render already beside it, and the `.json`, filed
    again; a render that fails is removed by `review.write`, and its note
    kept in the `.json`."""
    formats = ["md"]
    formats += [
        f for f in ("tex", "pdf") if review.report_path(draft_path, "provenance", f).exists()
    ]
    notes: list[str] = []
    outer = events.current()

    def collect(event: events.Event) -> None:
        if event.get("kind") == "notice" and event.get("channel") == "note":
            notes.append(str(event["text"]))
        outer(event)

    with events.sink(collect):
        written = write_report(draft_path, formats, report)
    command = INVOCATION.command({"draft": draft_path, "formats": formats})
    payload = review.placed(
        envelope("review provenance", command),
        _citation_provenance_render.provenance_payload(report, command),
    )
    written["json"] = review.write_json(draft_path, "provenance", results.noted(payload, notes))
    return written


def recheck(draft: Path) -> Report:
    """Re-score only the sentences missing from the filed report, reuse the
    rest, and file the report again in every format it has: one filed
    report, so the cards, `--line` and `agenda --accept` read one evidence."""
    draft_path = review.reviewable(draft)
    report = build_report(draft_path, _known(_sources_cards.filed(draft_path, "provenance")))
    _refiled(draft_path, report)
    return report
