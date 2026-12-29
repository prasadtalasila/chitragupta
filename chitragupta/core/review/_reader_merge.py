"""One read-through's findings put into the report that holds the others."""

from chitragupta.core.draft.draft_diff._sections import cuts
from chitragupta.core.profile import term_key
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.core.review._reader_checks import ReaderFinding, carried, finding_id
from chitragupta.core.review._reader_handover import Reading
from chitragupta.core.review._reader_report import Held, Now, Part, standing


def _covered(part: Part, reading: Reading, at: Now) -> bool:
    """Whether `reading` read all that `part` did: a section's subsections are read with it."""
    if part["card"] != reading.part["card"]:
        return False
    if reading.lines is None or part["section"] == reading.part["section"]:
        return True
    first, last = reading.lines
    named = [c.line for c in cuts(at.text, at.draft.suffix) if c.title == part["section"]]
    return bool(named) and all(first <= line <= last for line in named)


def _replaced(found: ReaderFinding, reading: Reading, gone: dict[str, None]) -> bool:
    if found["card"] != reading.part["card"]:
        return False
    if reading.lines is None:
        return True
    if found["id"] in gone:
        return found["section"] == reading.part["section"]
    first, last = reading.lines
    return first <= found["span"]["from_line"] and found["span"]["to_line"] <= last


def _in_order(found: Held, before: Held) -> Held:
    """Cards in the order they were first read, so a new read of one moves no other's rows."""
    rows = (*before.parts, *found.parts, *found.findings)
    order = list(dict.fromkeys(row["card"] for row in rows))
    parts = sorted(found.parts, key=lambda p: (order.index(p["card"]), p["section"] or ""))
    findings = sorted(found.findings, key=lambda f: order.index(f["card"]))
    return Held(parts, findings, found.glossary)


def merged(held: Held, reading: Reading, at: Now, accepted: set[str]) -> Held:
    earlier, gone = standing(held.findings, at)
    new = carried(reading.findings, earlier)
    ids = {found["id"] for found in new}
    out = [found for found in earlier if _replaced(found, reading, gone)]
    # A later read may miss what a person dismissed; it stays while its sentence does.
    dismissed = [
        f for f in out if f["id"] in accepted and f["id"] not in ids and f["id"] not in gone
    ]
    kept = [found for found in earlier if not _replaced(found, reading, gone)]
    lines = [*held.glossary, *reading.glossary]
    glossary = {(line["unit"], term_key(line["term"])): line for line in lines}
    parts = [part for part in held.parts if not _covered(part, reading, at)]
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
