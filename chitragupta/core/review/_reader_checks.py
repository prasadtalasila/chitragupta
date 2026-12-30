"""One finding of a read-through: whether it may be shown, where it is, and the id a re-read keeps.
A finding naming a citekey the ledger does not hold is never shown, however the key is written; no
key is repaired or guessed.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core.draft import citation_gate, quotes, spec, unit
from chitragupta.core.draft.dossier import DossierError, _glossary
from chitragupta.core.draft.registry import terms
from chitragupta.core.profile import term_key
from chitragupta.core.review import _ids
from chitragupta.core.wording import one_line
from chitragupta.core.review._claim_span import ClaimSpan, line_at, span_at
from chitragupta.core.review._named import LeftOut, named
from chitragupta.core.review._reader_places import Layout
from chitragupta.core.review._taught import Taught
from chitragupta.core.review.feedback import MAX_TEXT

Kind = Literal["wording", "correction"]
KINDS = ("wording", "correction")


class ReaderFinding(TypedDict):
    id: str
    kind: Kind
    card: str
    section: str | None
    # Which of the headings with that title, from 1.
    nth: int | None
    # The line the quote starts on, and the place's span; quote and place are the draft's own words.
    line: int
    span: ClaimSpan
    place: str
    quote: str
    term: str | None
    # "other": the reader knows the word, and it means something else here.
    sense: Literal["other"] | None
    # The card line a wording finding breaks; a correction breaks none.
    rule: str | None
    why: str
    fix: str


class GlossaryLine(TypedDict):
    term: str
    definition: str
    unit: str
    title: str
    sentence: str


@dataclass(frozen=True)
class Place:
    draft: Path
    text: str
    card: str
    citable: set[str]
    section: str | None = None
    first: int = 1
    last: int | None = None
    nth: int | None = None

    @property
    def latex(self) -> bool:
        return citation_gate.is_latex(self.draft)

    @cached_property
    def layout(self) -> Layout:
        return Layout(self.text, self.latex)


def finding_id(
    kind: Kind, card: str, section: str | None, place: str, term: str | None, quote: str
) -> str:
    return _ids.finding_id(
        "reader",
        f"reader-{kind}",
        section or "",
        card if kind == "wording" else "",
        one_line(place),
        term_key(term) if term else one_line(quote),
    )


def _text(said: Mapping, key: str, *, needed: bool = True) -> str | None:
    value = said.get(key)
    if value is None and not needed:
        return None
    if not isinstance(value, str) or (needed and not value.strip()):
        raise LeftOut(f"its `{key}` is missing, empty or not text; give the {key} as text.")
    # The quote and the sentence must be in a text as written, which bounds them.
    if key not in ("quote", "sentence") and len(value) > MAX_TEXT:
        raise LeftOut(f"its `{key}` is longer than {MAX_TEXT} characters; shorten it.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise LeftOut(f"its `{key}` holds a character that cannot be written; resend it.") from exc
    return value.strip() or None


def _sense(said: Mapping, kind: Kind, term: str | None) -> Literal["other"] | None:
    given = said.get("sense")
    if given not in (None, "other"):
        raise LeftOut('its `sense` is unknown; give "other", or leave it out.')
    return "other" if given and term and kind == "wording" else None


def _unheld(texts: list[str | None], citable: set[str]) -> str | None:
    keys = (key for text in texts for key in named(text or ""))
    return next((key for key in keys if key not in citable), None)


def _named(texts: list[str | None], citable: set[str]) -> None:
    key = _unheld(texts, citable)
    if key is not None:
        raise LeftOut(f"it names {key}, which is not a parsed paper in the ledger.")


def showable(found: ReaderFinding, citable: set[str]) -> bool:
    """A paper may leave the ledger after the finding was filed."""
    return _unheld([found[key] for key in ("why", "fix", "term", "rule")], citable) is None


def _located(quote: str, at: Place) -> tuple[int, int]:
    found = quotes.find(at.text, quote)
    if not found:
        raise LeftOut("its quote is not in the draft as written.")
    if len(found) > 1:
        raise LeftOut(f"its quote is in the draft {len(found)} times; quote more of the sentence.")
    span = span_at(at.text, *found[0])
    if span["from_line"] < at.first or (at.last is not None and span["to_line"] > at.last):
        raise LeftOut("its quote is outside the section.")
    return found[0]


def checked(said: Mapping, at: Place) -> ReaderFinding:
    """Raises `LeftOut`, saying what to correct, when `said` may not be shown."""
    if not isinstance(said, Mapping):
        raise LeftOut("it is not an object holding kind, quote, why and fix.")
    kind = said.get("kind")
    if kind not in KINDS:
        raise LeftOut('its `kind` is missing or unknown; give "wording" or "correction".')
    quote, why, fix = (_text(said, key) for key in ("quote", "why", "fix"))
    term = _text(said, "term", needed=False)
    rule = _text(said, "rule", needed=False) if kind == "wording" else None
    sense = _sense(said, kind, term)
    _named([why, fix, term, rule], at.citable)
    start, end = _located(quote, at)
    first, last = at.layout.place(start, end)
    span = span_at(at.text, first, last)
    return ReaderFinding(
        id=finding_id(kind, at.card, at.section, at.text[first:last], term, at.text[start:end]),
        kind=kind,
        card=at.card,
        section=at.section,
        nth=at.nth,
        line=line_at(at.text, start),
        span=span,
        place=at.text[first:last],
        quote=at.text[start:end],
        term=term,
        sense=sense,
        rule=rule,
        why=why,
        fix=fix,
    )


def _overlap(one: ReaderFinding, other: ReaderFinding) -> bool:
    """By position in the place; by containment when a quote is not found in it."""
    place = one_line(one["place"])
    first, second = (one_line(f["quote"]) for f in (one, other))
    here, there = quotes.find(place, first), quotes.find(place, second)
    if not (here and there):
        return first in second or second in first
    return any(a < d and c < b for a, b in here for c, d in there)


def same(a: ReaderFinding, b: ReaderFinding) -> bool:
    if a["kind"] != b["kind"] or one_line(a["place"]) != one_line(b["place"]):
        return False
    if a["kind"] == "wording" and a["card"] != b["card"]:
        return False
    if a["term"] and b["term"] and a["kind"] == "wording":
        return term_key(a["term"]) == term_key(b["term"])
    return (a["kind"] == "correction" or not (a["term"] or b["term"])) and _overlap(a, b)


def _nearness(a: ReaderFinding, b: ReaderFinding) -> int:
    """0 for one quote, 1 for quotes that overlap, 2 for the same term alone."""
    if one_line(a["quote"]) == one_line(b["quote"]):
        return 0
    return 1 if _overlap(a, b) else 2


def _handed(new: list[ReaderFinding], earlier: list[ReaderFinding]) -> dict[int, str]:
    """The nearest match first, so a finding that did not change keeps its id."""
    handed: dict[int, str] = {}
    free = list(earlier)
    for nearness in (0, 1, 2):
        for index, found in enumerate(new):
            near = (e for e in free if same(found, e) and _nearness(found, e) == nearness)
            match = None if index in handed else next(near, None)
            if match:
                handed[index] = match["id"]
                free = [e for e in free if e["id"] != match["id"]]
    return handed


def _unused(wanted: str, used: set[str]) -> str:
    candidate, number = wanted, 0
    while candidate in used:
        number += 1
        candidate = _ids.finding_id(wanted, number)
    used.add(candidate)
    return candidate


def carried(new: list[ReaderFinding], earlier: list[ReaderFinding]) -> list[ReaderFinding]:
    handed = _handed(new, earlier)
    used = {e["id"] for e in earlier} | set(handed.values())
    return [
        {**found, "id": handed[index] if index in handed else _unused(found["id"], used)}
        for index, found in enumerate(new)
    ]


def _title(book: str, unit_id: str) -> str:
    try:
        titles = {entry["id"]: entry["title"] for entry in unit.acceptance_units(Path(book))}
    except (unit.UnitError, spec.SpecError, OSError, UnicodeDecodeError) as exc:
        raise LeftOut(f"the outline of {book} cannot be read: {exc}") from exc
    return titles.get(unit_id, unit_id)


def _chapter(unit_id: str, earlier: Taught) -> Path:
    paths = {Path(each).stem: Path(each) for each in earlier["drafts"]}
    if unit_id not in paths:
        raise LeftOut(f"{unit_id} is not an earlier chapter of this book; give its unit id.")
    return paths[unit_id]


def _lacking(path: Path, term: str, title: str) -> str:
    try:
        text = path.read_text(encoding="utf-8")
        rows = _glossary.glossary_entries(path)
    except (DossierError, OSError, UnicodeDecodeError) as exc:
        raise LeftOut(f"{title} cannot be read: {exc}") from exc
    if terms.term_key(term) in {terms.term_key(row.term) for row in rows}:
        raise LeftOut(f"{title} already has {term} in its glossary.")
    return text


def glossary_line(said: Mapping, earlier: Taught, citable: set[str]) -> GlossaryLine:
    """Raises `LeftOut` unless the sentence is in the earlier chapter once and its glossary lacks
    the term.
    """
    if not isinstance(said, Mapping):
        raise LeftOut("it is not an object holding term, unit, sentence and definition.")
    term, unit_id, sentence, definition = (
        _text(said, key) for key in ("term", "unit", "sentence", "definition")
    )
    _named([term, definition], citable)
    path = _chapter(unit_id, earlier)
    title = _title(earlier["book"] or "", unit_id)
    text = _lacking(path, term, title)
    found = quotes.find(text, sentence)
    if len(found) != 1:
        raise LeftOut(f"its sentence is in {title} {len(found)} times; it must be there once.")
    return GlossaryLine(
        term=term,
        definition=one_line(definition),
        unit=unit_id,
        title=title,
        sentence=text[slice(*found[0])],
    )
