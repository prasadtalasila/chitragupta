"""One card per copied or restated passage: the source's wording marked
against the draft's, every paper it matches, and whether a person accepted
it. Built from the scan's findings, which are arguments: `verbatim_check`
builds one line's cards from here, so nothing here may import it back."""

from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Literal, TypedDict

from chitragupta.core.draft import citation_gate, dossier
from chitragupta.core.draft.dossier._sections import Section
from chitragupta.core.review import _blocks, _units
from chitragupta.core.review._claim_span import ClaimSpan, span_at
from chitragupta.core.review._sources_cards import SourcePassage
from chitragupta.core.review._verbatim_passage import Passages
from chitragupta.core.review._verbatim_quote import QuoteEdit, quote_edit
from chitragupta.core.review.agenda import _accept, _stale
from chitragupta.core.review.agenda._identity import item_id, section_anchor
from chitragupta.core.review.agenda._items_findings import verbatim_run_items
from chitragupta.core.review.agenda._sources import AidSource
from chitragupta.core.review.passage_diff import Marked, marked

if TYPE_CHECKING:
    from chitragupta.core.review.verbatim_check._lexical import Scanned

DIGEST_NOTE = "A review digest is copied source text by design: no cards."

VerbatimKind = Literal["copied", "near copy", "restated"]
VerbatimState = Literal["open", "cited", "accepted"]


class AlsoIn(TypedDict):
    citekey: str
    page: int
    end_page: int


class VerbatimCard(TypedDict):
    id: str
    line: int
    span: ClaimSpan
    kind: VerbatimKind
    state: VerbatimState
    # Whether the paragraph cites any paper aligned here, and whether it
    # cites `citekey`, the one shown.
    cites_source: bool
    cites_shown: bool
    quoted: bool
    citekey: str
    page: int
    end_page: int
    score: float | None
    matched_words: int
    draft: list[Marked]
    # None on a copied card, and where the source's text is not known, as
    # for an exact run with one word changed.
    source: list[Marked] | None
    passage: SourcePassage | None
    also: list[AlsoIn]
    quote: QuoteEdit | None
    agenda_ids: list[str]
    accepted_ids: list[str]
    # Whether the filed report lacks an id Accept needs.
    needs_refile: bool


def standing_note(draft: Path) -> str | None:
    return DIGEST_NOTE if _units.resolve_standing(draft)[1] == "digest" else None


def _end(finding: dict) -> int:
    return finding["start"] + finding["span_words"]


def _cites_shown(finding: dict, scanned: "Scanned") -> bool:
    paragraphs = scanned.paragraph_citekeys[finding["paragraph"] - 1 : finding["end_paragraph"]]
    return any(finding["citekey"] in keys for keys in paragraphs)


def _shown_first(finding: dict, scanned: "Scanned") -> tuple:
    cited = _cites_shown(finding, scanned)
    return -finding["span_words"], not cited, finding["citekey"], finding["page"]


def _passages(findings: Sequence[dict], scanned: "Scanned") -> list[list[dict]]:
    """The findings of each passage, the shown one first. Lexical runs that
    contain one another are one passage; mere overlap is two, and a
    restatement is always its own."""
    lexical = [f for f in findings if f["tier"] != "embedding"]
    groups: list[list[dict]] = []
    for finding in sorted(lexical, key=lambda f: _shown_first(f, scanned)):
        for group in groups:
            if group[0]["start"] <= finding["start"] and _end(finding) <= _end(group[0]):
                group.append(finding)
                break
        else:
            groups.append([finding])
    groups += [[f] for f in findings if f["tier"] == "embedding"]
    return sorted(groups, key=lambda group: (group[0]["char_start"], -group[0]["char_end"]))


def _also(group: list[dict]) -> Iterator[AlsoIn]:
    seen = {(group[0]["citekey"], group[0]["page"], group[0]["end_page"])}
    for finding in group[1:]:
        place = (finding["citekey"], finding["page"], finding["end_page"])
        if place not in seen:
            seen.add(place)
            yield AlsoIn(citekey=place[0], page=place[1], end_page=place[2])


def _agenda_ids(group: list[dict], sections: list[Section]) -> list[str]:
    """`verbatim_run_items`' ids for these findings, each once."""
    return list(
        dict.fromkeys(
            item_id(
                "verbatim",
                "verbatim-run",
                section_anchor(sections, finding["line"]),
                finding["citekey"],
                finding["fragment"],
            )
            for finding in group
        )
    )


def _acceptable(filed: dict | None, sections: list[Section], text: str) -> set[str]:
    """The ids `agenda --accept` resolves: the filed report's, less the
    runs the agenda refuses as stale."""
    if filed is None or not isinstance(filed.get("findings"), list):
        return set()
    items = verbatim_run_items(AidSource(available=True, data=filed), sections)
    return {item.id for item in _stale.partition(text, items)[0]}


def _kind(finding: dict) -> VerbatimKind:
    """`copied` only when every word is the source's: an exact run may span
    a changed word."""
    if finding["tier"] == "embedding":
        return "restated"
    whole = finding["tier"] == "exact" and finding["matched_words"] == finding["span_words"]
    return "copied" if whole else "near copy"


def _marked(finding: dict) -> tuple[list[Marked], list[Marked] | None]:
    if finding["tier"] == "exact" or finding["source_text"] is None:
        return [Marked(text=finding["draft_text"], mark="none")], None
    return marked(finding["draft_text"], finding["source_text"])


def _state(finding: dict, accepted: bool) -> VerbatimState:
    if accepted:
        return "accepted"
    return "cited" if finding["tier"] == "embedding" and finding["cites_source"] else "open"


def cards(
    draft: Path, scanned: "Scanned", findings: Sequence[Mapping], filed: dict | None
) -> list[VerbatimCard]:
    """One card per passage of `findings`, as `published` gives them, in
    draft order. `scanned` is the scan their positions are in, and `filed`
    the report `agenda --accept` would read."""
    sections = dossier.sections(scanned.text)
    recorded = _accept.accepted_ids(_accept.load(draft))
    acceptable = _acceptable(filed, sections, scanned.text)
    latex, passages = citation_gate.is_latex(draft), Passages()
    built = []
    for group in _passages([dict(f) for f in findings if f["severity"] != "quoted"], scanned):
        shown = group[0]
        ids = _agenda_ids(group, sections)
        accepted_ids = [each for each in ids if each in recorded]
        draft_side, source_side = _marked(shown)
        held = passages.holding(shown)
        built.append(
            VerbatimCard(
                id=shown["id"],
                line=shown["line"],
                span=span_at(scanned.text, shown["char_start"], shown["char_end"]),
                kind=_kind(shown),
                state=_state(shown, accepted_ids == ids),
                cites_source=shown["cites_source"],
                cites_shown=_cites_shown(shown, scanned),
                quoted=shown["quoted"],
                citekey=shown["citekey"],
                page=shown["page"],
                end_page=shown["end_page"],
                score=shown["score"],
                matched_words=shown["matched_words"],
                draft=draft_side,
                source=source_side,
                passage=passages.located(shown["citekey"], held),
                also=list(_also(group)),
                quote=quote_edit(shown, scanned, held and held["text"], latex=latex),
                agenda_ids=ids,
                accepted_ids=accepted_ids,
                needs_refile=not acceptable.issuperset(ids),
            )
        )
    return built


def line_cards(
    draft: Path,
    scanned: "Scanned",
    findings: Sequence[Mapping],
    filed: dict | None,
    line: int,
) -> list[VerbatimCard]:
    """The cards touching the block holding `line`, as `uncited --line`
    reads a block; none when no block holds it."""
    blocks = [(start, end) for start, end, _ in _blocks.spans(scanned.text.splitlines())]
    held = [(start, end) for start, end in blocks if start <= line <= end]
    return [
        card
        for card in cards(draft, scanned, findings, filed)
        if any(
            card["span"]["from_line"] <= end and start <= card["span"]["to_line"]
            for start, end in held
        )
    ]
