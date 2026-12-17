"""The Coverage cards: for each draft section, the uncited papers that the
section's own recorded queries found, beside what `rejected.md` already
turned down.

Reads the filed `<stem>.coverage.json` and never runs a search: on a large
draft that run takes half a minute. What can change without a search is
recomputed on every call -- the citations, `rejected.md`, the headings and
where each query belongs -- so a save or a rejection shows at once.
"""

from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import config, results, review
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import OUTLINE_MD, dossier_dir, known_citekeys
from chitragupta.core.draft.dossier._citekeys import MARK, rejected_row_lines
from chitragupta.core.draft.dossier._outline import parse
from chitragupta.core.draft.dossier._retrieval import (
    recorded_queries,
    recorded_queries_with_section,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.review import _coverage_run, _sources_cards
from chitragupta.core.review._coverage_passage import CoveragePassage
from chitragupta.core.review._coverage_place import Heading, Method, place_queries
from chitragupta.core.review._coverage_findings import (
    UNCITED_CANDIDATES,
    CoverageHit,
    cited_citekeys,
)

ReportState = Literal["missing", "current", "stale"]


class CoverageRow(TypedDict):
    citekey: str
    title: str
    best_rank: int
    queries: list[CoverageHit]
    passage: CoveragePassage | None


class RejectedRow(TypedDict):
    citekey: str
    reason: str
    query: str
    by_card: bool
    date: str | None


class PlacedQuery(TypedDict):
    query: str
    method: Method


class CoverageCard(TypedDict):
    id: str
    heading: str | None
    line: int
    queries: list[PlacedQuery]
    to_judge: list[CoverageRow]
    rejected: list[RejectedRow]


class CandidatesPayload(review.AidEnvelope, results.Noted):
    report: ReportState
    # retrieval.md's distinct queries, filed or not: none means nothing to run.
    recorded_queries: int
    queries_total: int
    last_seconds: float | None
    cards: list[CoverageCard]
    # Whether the webapp is running coverage for this draft: only it can
    # know, so the CLI prints false.
    coverage_running: bool


def best_query(card: CoverageCard, row: CoverageRow) -> str:
    """The query of `card` that ranked `row`'s paper best: what put it here."""
    mine = {placed["query"] for placed in card["queries"]}
    return next(
        hit["query"]
        for hit in row["queries"]
        if hit["query"] in mine and hit["rank"] == row["best_rank"]
    )


def _state(draft: Path, filed: dict | None) -> ReportState:
    if filed is None:
        return "missing"
    stamp = review.report_path(draft, "coverage", "json").stat().st_mtime
    ledger = config.LEDGER_PATH.stat().st_mtime if config.LEDGER_PATH.exists() else 0.0
    asked = set(filed.get("queries", []))
    findings = [f for f in filed.get("findings", []) if f.get("status") == UNCITED_CANDIDATES]
    old = any("queries" not in finding for finding in findings)
    missing = not set(recorded_queries(dossier_dir(draft))) <= asked
    return "stale" if old or missing or ledger > stamp else "current"


def report_state(draft: Path) -> ReportState:
    return _state(draft, _sources_cards.filed(draft, "coverage"))


def _genre(draft: Path) -> str | None:
    root = config.DRAFTS_DIR.resolve()
    parts = draft.resolve().relative_to(root).parts if draft.resolve().is_relative_to(root) else ()
    return parts[0] if len(parts) > 1 else None


def _rejected(folder: Path, known: set[str] | None) -> dict[str, list[RejectedRow]]:
    path = folder / "rejected.md"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    found: dict[str, list[RejectedRow]] = {}
    for number, key, query, reason in rejected_row_lines(folder, known):
        mark = MARK.search(lines[number - 1].rstrip().rstrip("|"))
        found.setdefault(key, []).append(
            RejectedRow(
                citekey=key,
                reason=reason,
                query=query,
                by_card=mark is not None,
                date=mark.group(1) if mark else None,
            )
        )
    return found


def _merged(rows: list[RejectedRow]) -> RejectedRow:
    """One row per rejected key: a key rejected twice is still one paper."""
    mine = next((row for row in rows if row["by_card"]), None)
    return RejectedRow(
        citekey=rows[0]["citekey"],
        reason="; ".join(row["reason"] for row in rows),
        query=rows[0]["query"],
        by_card=mine is not None,
        date=mine["date"] if mine else None,
    )


def _group_key(heading: Heading | None) -> str:
    return "whole" if heading is None else f"h{heading.line}"


def _placed(draft: Path, asked: list[str]) -> dict[str, CoverageCard]:
    """One empty card per section (or Whole draft) a recorded query belongs to."""
    folder = dossier_dir(draft)
    outline_path = folder / OUTLINE_MD
    outline = parse(outline_path.read_text(encoding="utf-8")) if outline_path.is_file() else None
    placed = place_queries(
        draft.read_text(encoding="utf-8"),
        asked,
        genre=_genre(draft),
        outline=outline,
        logged=recorded_queries_with_section(folder),
        latex=citation_gate.is_latex(draft),
    )
    cards: dict[str, CoverageCard] = {}
    for query in asked:
        heading = placed[query].heading
        card = cards.setdefault(
            _group_key(heading),
            CoverageCard(
                id=_group_key(heading),
                heading=heading.title if heading else None,
                line=heading.line if heading else 0,
                queries=[],
                to_judge=[],
                rejected=[],
            ),
        )
        card["queries"].append(PlacedQuery(query=query, method=placed[query].method))
    return cards


def _file(card: CoverageCard, finding: dict, rejected: dict[str, list[RejectedRow]]) -> None:
    """`finding` onto `card` when one of the card's queries found it."""
    key, hits = finding["citekey"], finding.get("queries", [])
    mine = {placed["query"] for placed in card["queries"]}
    ranks = [hit["rank"] for hit in hits if hit["query"] in mine]
    if not ranks:
        return
    if key in rejected:
        card["rejected"].append(_merged(rejected[key]))
        return
    card["to_judge"].append(
        CoverageRow(
            citekey=key,
            title=finding.get("title") or "",
            best_rank=min(ranks),
            queries=hits,
            passage=finding.get("passage"),
        )
    )


def _cards(draft: Path, filed: dict) -> list[CoverageCard]:
    known = known_citekeys()
    cards = _placed(draft, list(filed.get("queries", [])))
    cited = cited_citekeys(draft)
    rejected = _rejected(dossier_dir(draft), known)
    for finding in filed.get("findings", []):
        key = finding["citekey"]
        if finding.get("status") != UNCITED_CANDIDATES or key in cited:
            continue
        if known is None or key in known:
            for card in cards.values():
                _file(card, finding, rejected)
    order = {key: index for index, key in enumerate(rejected)}
    for card in cards.values():
        card["to_judge"].sort(key=lambda row: (row["best_rank"], row["citekey"]))
        card["rejected"].sort(key=lambda row: order[row["citekey"]])
    return sorted(cards.values(), key=lambda card: card["line"])


INVOCATION = Invocation("review candidates", Positional("draft", kind="path"))


@results.command(INVOCATION)
def build_candidates(draft: Path, *, envelope: Envelope) -> CandidatesPayload:
    """Every section's card, in line order; none while no report is filed,
    so an unchecked draft never reads as one with nothing to judge."""
    draft = review.reviewable(draft)
    filed = _sources_cards.filed(draft, "coverage")
    return CandidatesPayload(
        **review.placed(envelope, review.envelope(draft, "coverage", envelope["command"])),
        report=_state(draft, filed),
        recorded_queries=len(recorded_queries(dossier_dir(draft))),
        queries_total=len(filed.get("queries", [])) if filed else 0,
        last_seconds=_coverage_run.last_seconds(draft),
        cards=_cards(draft, filed) if filed else [],
        coverage_running=False,
    )


__all__ = [
    "CoverageCard",
    "CandidatesPayload",
    "CoverageRow",
    "RejectedRow",
    "build_candidates",
]
