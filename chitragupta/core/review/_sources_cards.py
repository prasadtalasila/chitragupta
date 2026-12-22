"""Each citation's Source card, built from evidence already computed:
provenance's findings, the filed support report and the acceptance
record. Nothing here scores. The draft's claims are an argument, so
`citation_provenance` builds one line's cards without importing back."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import review
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier._sections import Section
from chitragupta.core.draft.paper_passages import PaperPassage, paper_passages, passage_digest
from chitragupta.core.refusals import NotFound, Refusal
from chitragupta.core.review._citation_provenance_render import finding_id
from chitragupta.core.review._claim_span import ClaimSpan, span_of
from chitragupta.core.review.agenda import _accept
from chitragupta.core.review.agenda._identity import item_id, section_anchor

ReportState = Literal["missing", "current", "stale"]

SourceState = Literal["supported", "weak", "no support", "check", "edited", "accepted"]

BANDS: dict[str, SourceState] = {
    "supported": "supported",
    "weak": "weak",
    "no support found": "no support",
}


class SourcePassage(TypedDict):
    page: int | None
    text: str | None
    digest: str | None
    index: int | None
    count: int | None


class SourceSupport(TypedDict):
    score: float | None
    same_passage: bool
    passage: SourcePassage | None
    # False when the support report predates recording which passage it
    # scored: such a score is never shown as the shown passage's.
    passage_known: bool
    stale: bool


class SourceCard(TypedDict):
    id: str
    line: int
    citekey: str
    claim: str
    band: str | None
    state: SourceState
    passage: SourcePassage | None
    support: SourceSupport | None
    note: str | None
    # The citing sentence in the draft on disk; None while edited.
    span: ClaimSpan | None
    agenda_ids: list[str]
    accepted_ids: list[str]


def filed(draft: Path, aid: str) -> dict | None:
    """`aid`'s filed `.json` for `draft`, or None when absent or unreadable."""
    path = review.report_path(draft, aid, "json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def report_state(draft: Path, aid: str, filed_report: dict | None) -> ReportState:
    """`aid`'s filed report against the draft's mtime: `filed_report` is
    what `filed(draft, aid)` read, so the state and its content agree."""
    if filed_report is None:
        return "missing"
    path = review.report_path(draft, aid, "json")
    return "stale" if path.stat().st_mtime < draft.stat().st_mtime else "current"


def by_id(findings: list[dict]) -> dict[str, list[dict]]:
    found: dict[str, list[dict]] = {}
    for finding in findings:
        found.setdefault(finding["id"], []).append(finding)
    return found


def _pick(findings: list[dict] | None, line: int) -> dict | None:
    """The finding filed on `line`, else the first with that id: two
    sentences with the same text and citekey share one id."""
    if not findings:
        return None
    return next((f for f in findings if f.get("line") == line), findings[0])


class Papers:
    """Each cited paper's passage digests, in `/api/paper`'s order."""

    def __init__(self) -> None:
        self._digests: dict[str, dict[str, int]] = {}
        self._shown: dict[str, list[PaperPassage]] = {}

    def _load(self, citekey: str) -> None:
        if citekey in self._shown:
            return
        try:
            shown = paper_passages(citekey)["passages"]
        except NotFound:
            shown = []
        digests: dict[str, int] = {}
        for index, passage in enumerate(shown):
            digests.setdefault(passage_digest(passage["text"]), index)
        self._digests[citekey], self._shown[citekey] = digests, shown

    def shown(self, citekey: str) -> list[PaperPassage]:
        """The paper's passages; none for one that cannot be read, whatever
        the reason."""
        try:
            self._load(citekey)
        except Refusal:
            return []
        return self._shown[citekey]

    def located(self, citekey: str, page, text: str | None, digest: str | None) -> SourcePassage:
        self._load(citekey)
        index = self._digests[citekey].get(digest) if digest else None
        return SourcePassage(
            page=page, text=text, digest=digest, index=index, count=len(self._shown[citekey])
        )


@dataclass
class Evidence:
    sections: list[Section]
    provenance: dict[str, list[dict]]
    support: dict[str, list[dict]] | None
    accepted: set[str]
    lines: list[str]
    papers: Papers = field(default_factory=Papers)


def evidence(draft: Path, text: str, provenance: list[dict]) -> Evidence:
    support = filed(draft, "support")
    return Evidence(
        sections=dossier.sections(text),
        provenance=by_id(provenance),
        support=None if support is None else by_id(support.get("findings", [])),
        accepted=_accept.accepted_ids(_accept.load(draft)),
        lines=text.splitlines(),
    )


def _passage(citekey: str, raw: dict | None, papers: Papers) -> SourcePassage | None:
    if raw is None:
        return None
    text = raw.get("text")
    return papers.located(citekey, raw.get("page"), text, passage_digest(text) if text else None)


def _support(
    citekey: str, scored: dict | None, shown: SourcePassage | None, ev: Evidence
) -> SourceSupport | None:
    if ev.support is None:
        return None
    unscored = SourceSupport(
        score=None, same_passage=False, passage=None, passage_known=False, stale=scored is None
    )
    if scored is None or scored.get("note") is not None:
        return unscored
    raw = scored.get("passage")
    digest = raw.get("digest") if isinstance(raw, dict) else None
    if not isinstance(digest, str):
        return SourceSupport(**{**unscored, "score": scored["score"]})
    same = shown is not None and digest == shown["digest"]
    other = None if same else ev.papers.located(citekey, raw.get("page"), None, digest)
    return SourceSupport(
        score=scored["score"], same_passage=same, passage=other, passage_known=True, stale=False
    )


def _ids(
    citekey: str, claim: str, found: dict, scored: dict | None, ev: Evidence
) -> tuple[str, str | None]:
    """The `unsupported-claim` id, raised or not, and the `claim-support`
    id when support scored the claim; each on its filed finding's line, as
    the agenda anchors it."""
    section = section_anchor(ev.sections, found.get("line"))
    unsupported = item_id("provenance", "unsupported-claim", section, citekey, claim)
    if scored is None or scored.get("note") is not None:
        return unsupported, None
    section = section_anchor(ev.sections, scored.get("line"))
    return unsupported, item_id("support", "claim-support", section, citekey, claim)


@dataclass
class Built:
    card: SourceCard
    unsupported_id: str | None = None
    support_id: str | None = None


def build(line: int, citekey: str, claim: str, ev: Evidence) -> Built:
    """One card, its state the band's (or `edited`), before the check rank
    and the acceptance record settle it."""
    card_id = finding_id(citekey, claim)
    found = _pick(ev.provenance.get(card_id), line)
    scored = _pick(ev.support.get(card_id), line) if ev.support is not None else None
    card = SourceCard(
        id=card_id,
        line=line,
        citekey=citekey,
        claim=claim,
        band=None,
        state="edited",
        passage=None,
        support=_support(citekey, scored, None, ev),
        note=None,
        span=None,
        agenda_ids=[],
        accepted_ids=[],
    )
    if found is None:
        return Built(card)
    shown = _passage(citekey, found.get("passage"), ev.papers)
    unsupported, support_id = _ids(citekey, claim, found, scored, ev)
    card.update(
        band=found.get("band"),
        state=BANDS.get(found.get("band", ""), "no support"),
        passage=shown,
        support=_support(citekey, scored, shown, ev),
        note=found.get("note"),
        span=span_of(ev.lines, line, citekey),
        agenda_ids=[
            *([unsupported] if found.get("band") != "supported" else []),
            *([support_id] if support_id else []),
        ],
    )
    return Built(card, unsupported, support_id)


def check_ids(cards: list[SourceCard], count: int) -> set[str]:
    """The `count` lowest current entailment scores among citations whose
    wording band is "supported": a rank, never a cutoff, since support is
    ranked, never banded (docs/REVIEW.md). Accepted cards stay in the rank,
    so accepting one never promotes the next; one id counts once."""
    scores: dict[str, float] = {}
    for card in cards:
        support = card["support"]
        if card["band"] != "supported" or support is None or not support["passage_known"]:
            continue
        scores.setdefault(card["id"], support["score"])
    return set(sorted(scores, key=lambda key: (scores[key], key))[:count])


def settle(built: Built, checked: set[str], accepted: set[str]) -> SourceState:
    """edited > accepted > check > band. An accepted card comes back only
    when it is "check" and that check's `claim-support` id is unrecorded
    (#1486 decision 10, option A)."""
    card = built.card
    if card["state"] == "edited":
        return "edited"
    in_check = card["id"] in checked
    if built.unsupported_id in accepted or built.support_id in accepted:
        if not (in_check and built.support_id not in accepted):
            return "accepted"
    return "check" if in_check else card["state"]


def cards(
    draft: Path,
    claims: list[tuple[int, str, str]],
    provenance: list[dict],
    count: int,
    text: str | None = None,
) -> tuple[list[SourceCard], Evidence]:
    """One card per (line, citekey) of `claims`, in line order; `text`, the
    draft as `claims` read it, so every span is in that one text."""
    text = draft.read_text(encoding="utf-8") if text is None else text
    ev = evidence(draft, text, provenance)
    seen: set[tuple[int, str]] = set()
    built = []
    for line, citekey, claim in sorted(claims, key=lambda each: each[0]):
        if (line, citekey) not in seen:
            seen.add((line, citekey))
            built.append(build(line, citekey, claim, ev))
    checked = check_ids([each.card for each in built], count)
    for each in built:
        each.card["state"] = settle(each, checked, ev.accepted)
        recorded = (each.unsupported_id, each.support_id)
        each.card["accepted_ids"] = [i for i in recorded if i is not None and i in ev.accepted]
    return [each.card for each in built], ev
