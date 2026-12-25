"""The generation unit: one section's contract, and the record of its acceptance.

`input_digest` covers the inputs *only* (spec slice and sources). `accept` records digests of inputs
and prose so `status` can tell unwritten, unaccepted and changed-since apart. It runs the one
citation gate rather than adding a second.
"""

import json
from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core import config
from chitragupta.core.draft import spec
from chitragupta.core.draft.spec._align import align_chapter, chapters, section_described
from chitragupta.core.draft.spec._edit import changed_parts
from chitragupta.core.refusals import Conflict

UNITS_DIRNAME = "units"


class UnitError(Conflict):
    pass


def _parsed_spec(book: Path) -> tuple[str, dict]:
    """Refused wholesale: a contract built from a half-parsed spec would hash inputs nobody
    approved.
    """
    path = spec.spec_path(book)
    if not path.is_file():
        raise UnitError(
            f"No spec at {path}. Write one with `{prog_for('draft')} spec init {book}`."
        )
    text = path.read_text(encoding="utf-8")
    parsed = spec.parse(text)
    if parsed["problems"]:
        raise UnitError(
            f"{path} does not parse: {len(parsed['problems'])} problem(s). "
            f"`{prog_for('draft')} spec show {book}` lists them."
        )
    return text, parsed


# A unit id must stay one path component, or a record is written outside content/. Two roots are
# checked: `units/` catches `..`, the spec directory catches a `units/` symlinked out of the tree.
def _inside(path: Path, *roots: Path) -> Path:
    if all(config.resolves_inside(path, root) for root in roots):
        return path
    raise UnitError(
        f"{path} resolves to {path.resolve()}, outside {roots[0]}: a unit id is one "
        "path component, not a path, and no directory above it may be a symlink out."
    )


def draft_path(book: Path, unit_id: str) -> Path:
    """In `dossier.find_draft`'s order; the `.md` name when neither exists."""
    for suffix in (".md", ".tex"):
        candidate = _inside(Path(book) / f"{unit_id}{suffix}", Path(book))
        if candidate.is_file():
            return candidate
    return _inside(Path(book) / f"{unit_id}.md", Path(book))


def record_path(book: Path, unit_id: str) -> Path:
    units = spec.spec_dir(book) / UNITS_DIRNAME
    return _inside(units / f"{unit_id}.json", units, spec.spec_dir(book))


def acceptance_units(book: Path) -> list[dict]:
    """What `accept` records, in outline order. Not `sections()`: the outline declares structure,
    acceptance records a file the gate runs on. A chapter described at section level is the unit;
    one described only at chapter level keeps its single section; a chapter with no sections is its
    own unit.
    """
    _, parsed = _parsed_spec(book)
    found: list[dict] = []
    for chapter, declared in chapters(parsed):
        # A generated page is written by nobody, so it is no unit.
        if chapter["id"] in spec.GENERATED:
            continue
        found.extend(
            [chapter] if section_described(chapter, declared) or not declared else declared
        )
    return found


def contract(book: Path, unit_id: str, sources: list[str]) -> dict:
    text, _ = _parsed_spec(book)
    units = acceptance_units(book)
    found = next((entry for entry in units if entry["id"] == unit_id), None)
    if found is None:
        raise UnitError(
            f"`{unit_id}` is not a unit of {spec.spec_path(book)}. It is accepted in: "
            + ", ".join(entry["id"] for entry in units)
        )
    return {
        "unit": unit_id,
        "kind": found["kind"],
        "title": found["title"],
        "ancestors": found["ancestors"],
        "ancestor_titles": found["ancestor_titles"],
        "brief": found["brief"],
        # Sorted and de-duplicated so the digest answers for the *set*.
        "sources": sorted(set(sources)),
        # Registry excerpts deliberately stay out: a registry grows with every acceptance, so
        # hashing it would mark every later unit stale.
        "registries": [],
        # POSIX spelling: the hash must match on Windows.
        "draft": draft_path(book, unit_id).as_posix(),
        "signed_off": _signed_off(book, text, found),
    }


def _signed_off(book: Path, text: str, found: dict) -> bool:
    """Asked of the unit's **chapter**, not the book, so revising one chapter's brief does not block
    every other chapter. Falls back to the whole-book digest when `signoff.md` has no chapter lines.
    """
    approved = spec.signed_off_chapters(book, text)
    if approved is None:
        return spec.recorded_digest(book) == spec.digest(text)
    chapter = chapter_of(found)
    return chapter in approved and chapter not in changed_parts(Path(book), text)


def changed_part(book: Path, unit_id: str) -> str | None:
    """The part whose id, heading or brief changed since the outline was signed, for this unit's
    chapter; None when it did not, or when no signed copy says.
    """
    text, _ = _parsed_spec(book)
    found = next((entry for entry in acceptance_units(book) if entry["id"] == unit_id), None)
    return None if found is None else changed_parts(Path(book), text).get(chapter_of(found))


def chapter_of(found: dict) -> str:
    """A chapter's last ancestor is its **part**, which is never in the approved set, so "last
    ancestor" would be wrong. Works on a contract too.
    """
    if found["kind"] != "chapter":
        return found["ancestors"][-1]
    # An outline entry keys its id `id`; a contract keys it `unit`.
    return found.get("id") or found["unit"]


def input_digest(built: dict) -> str:
    """Excludes `draft` and `signed_off`: neither is an input to the prose, so either would make a
    unit look stale for no reason. Parts are labelled so a citekey and a registry line cannot
    collide.
    """
    parts = [
        f"unit: {built['unit']}",
        f"in: {' > '.join(built['ancestors'])}",
        f"title: {built['title']}",
        "brief:",
        built["brief"],
        "sources:",
        *built["sources"],
        "registries:",
        *built["registries"],
    ]
    return spec.digest("\n".join(parts))


def record_text(built: dict, draft_text: str, citekeys: list[str]) -> str:
    """No timestamp: accepting an unchanged unit twice is byte-identical."""
    payload = {
        "unit": built["unit"],
        "input_digest": input_digest(built),
        "sources": built["sources"],
        "draft": built["draft"],
        "output_digest": spec.digest(draft_text),
        "citekeys": citekeys,
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def _record(book: Path, unit_id: str) -> dict | None:
    """None for a half-written or hand-edited record: it is not evidence of acceptance."""
    path = record_path(book, unit_id)
    if not path.is_file():
        return None
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return found if isinstance(found, dict) else None


def recorded_sources(book: Path, unit_id: str) -> list[str]:
    record = _record(book, unit_id)
    return [] if record is None else list(record.get("sources", []))


def misalignment(book: Path, chapter_id: str) -> str:
    """What `accept` refuses a chapter for, and what makes an accepted one stale: how its headings
    disagree with the outline's sections. Empty when they do not, when the outline does not describe
    it at section level, or when it is unwritten, or the first unit could never be accepted.
    """
    _, parsed = _parsed_spec(book)
    chapter, declared = next(each for each in chapters(parsed) if each[0]["id"] == chapter_id)
    report = align_chapter(book, chapter, declared)
    if not report.get("written"):
        return ""
    counts = {
        "not authored": len(report["not_authored"]),
        "not declared": len(report["not_declared"]),
        "renamed": len(report["renamed"]),
    }
    named = [f"{n} {what}" for what, n in counts.items() if n]
    if report["out_of_order"]:
        named.append("out of order")
    return ", ".join(named)


def state(book: Path, unit_id: str) -> str:
    """Rebuilt with the recorded sources, so "stale: inputs changed" means the *outline* moved;
    changing sources is a re-accept, not drift. Sections are not in the digest, so they are compared
    last, when the prose is known to be what was accepted.
    """
    path = draft_path(book, unit_id)
    if not path.is_file():
        return "unwritten"
    record = _record(book, unit_id)
    if record is None:
        return "drafted"
    built = contract(book, unit_id, record.get("sources", []))
    if record.get("input_digest") != input_digest(built):
        return "stale: inputs changed"
    if record.get("output_digest") != spec.digest(path.read_text(encoding="utf-8")):
        return "stale: draft changed since accepted"
    if misalignment(book, chapter_of(built)):
        return "stale: inputs changed"
    return "accepted"


def solutions_policy(book: Path) -> str:
    _, parsed = _parsed_spec(book)
    return parsed["solutions"]


def outline(book: Path) -> list[dict]:
    """Parts and chapters included: which ids exist at all, what a cross-reference resolves
    against.
    """
    _, parsed = _parsed_spec(book)
    return parsed["units"]


# Kept with no production caller: `acceptance_units` and `outline` are defined by contrast with it,
# and a regression test pins it.
def sections(book: Path) -> list[dict]:
    """The **structural** units: what a human approved and `spec align` checks against."""
    return [entry for entry in outline(book) if entry["kind"] == "section"]
