"""One read-through's findings put into the report that holds the others."""

from chitragupta.core.draft.draft_diff._sections import cuts
from chitragupta.core.profile import term_key
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.core.review._reader_checks import ReaderFinding, carried, finding_id
from chitragupta.core.review._reader_report import (
    Held,
    Now,
    Part,
    cards_of,
    named_in_ledger,
    section_key,
    settled,
    standing,
)
from chitragupta.core.review.reader._handover import Reading


def _heading(part: Part, at: Now) -> int | None:
    named = [c.line for c in cuts(at.text, at.draft.suffix) if c.title == part["section"]]
    nth = part["nth"] or 0
    return named[nth - 1] if 0 < nth <= len(named) else None


def _stays(part: Part, reading: Reading, at: Now, places: set[tuple]) -> bool:
    """Not what `reading` read again: a section's subsections are read with it. A part whose heading
    is gone cannot be read again, so it stays only for the findings it still has a place for.
    """
    if part["card"] != reading.part["card"]:
        return True
    if reading.lines is None:
        return False
    if part["section"] is None:
        return True
    line = _heading(part, at)
    if line is None:
        return section_key(part) in places
    first, last = reading.lines
    return not first <= line <= last


def _replaced(found: ReaderFinding, reading: Reading, gone: dict[str, None]) -> bool:
    if found["card"] != reading.part["card"]:
        return False
    if reading.lines is None:
        return True
    if found["id"] in gone:
        return section_key(found) == section_key(reading.part)
    first, last = reading.lines
    return first <= found["span"]["from_line"] and found["span"]["to_line"] <= last


def replaced(held: Held, reading: Reading, at: Now, accepted: set[str]) -> int | None:
    """How many open findings a reading that found nothing replaces; None for any other."""
    if reading.findings:
        return None
    earlier, gone = standing(named_in_ledger(held.findings, at), at)
    here = [f for f in earlier if f["id"] not in gone and _replaced(f, reading, gone)]
    return len(here) - len(settled(here, cards_of(here), accepted))


def _in_order(found: Held, before: Held) -> Held:
    """Cards in the order they were first read, so a new read of one moves no other's rows."""
    rows = (*before.parts, *found.parts, *found.findings)
    order = list(dict.fromkeys(row["card"] for row in rows))
    parts = sorted(
        found.parts, key=lambda p: (order.index(p["card"]), p["section"] or "", p["nth"] or 0)
    )
    findings = sorted(found.findings, key=lambda f: order.index(f["card"]))
    return Held(parts, findings, found.glossary)


def merged(held: Held, reading: Reading, at: Now, accepted: set[str]) -> Held:
    earlier, gone = standing(held.findings, at)
    new = carried(reading.findings, earlier)
    ids = {found["id"] for found in new}
    out = [found for found in earlier if _replaced(found, reading, gone)]
    # A later read may miss what a person dismissed; it stays while its sentence does, as a finding
    # of the part that read the sentence last.
    section, nth = reading.part["section"], reading.part["nth"]
    dismissed = [
        ReaderFinding(**{**f, "section": section, "nth": nth})
        for f in out
        if f["id"] in accepted and f["id"] not in ids and f["id"] not in gone
    ]
    kept = [found for found in earlier if not _replaced(found, reading, gone)]
    places = {section_key(found) for found in kept if found["id"] not in gone}
    parts = [part for part in held.parts if _stays(part, reading, at, places)]
    left = {section_key(part) for part in held.parts} - {section_key(part) for part in parts}
    kept = [f for f in kept if f["id"] not in gone or section_key(f) not in left]
    lines = [*held.glossary, *reading.glossary]
    glossary = {(line["unit"], term_key(line["term"])): line for line in lines}
    found = Held([*parts, reading.part], [*kept, *new, *dismissed], list(glossary.values()))
    return _in_order(found, held)


def moved(held: Held, card: str, to: str) -> tuple[Held, dict[str, str]]:
    """With the new id of each finding whose id names its card."""
    if not any(part["card"] == card for part in held.parts):
        raise NotFound(f"The report holds nothing read as `{card}`.")
    if any(part["card"] == to for part in held.parts):
        raise Conflict(f"This draft was already read as `{to}`; copy the card under a new name.")
    ids: dict[str, str] = {}
    findings = []
    for found in held.findings:
        if found["card"] == card:
            new = ReaderFinding(**{**found, "card": to})
            if found["kind"] == "wording":
                new["id"] = finding_id(
                    "wording", to, new["section"], new["place"], new["term"], new["quote"]
                )
                ids[found["id"]] = new["id"]
            found = new
        findings.append(found)
    parts = [Part(**{**p, "card": to}) if p["card"] == card else p for p in held.parts]
    return Held(parts, findings, held.glossary), ids
