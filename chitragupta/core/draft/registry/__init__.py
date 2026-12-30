"""The three consistency registries a book is checked against: terminology and notation, claims, and
cross-references.

Derived by a deterministic pass over accepted units only; nothing here is written by an LLM. A
cross-reference is never spelled `@id`: that is a citekey position. `check` exits 0: contradiction
is not decidable, and the second human sign-off covers it.
"""

import re
from pathlib import Path

from chitragupta.core import overlay
from chitragupta.core.draft import spec, unit

# Borrowed private conventions rather than a second regex for the same shape.
from chitragupta.core.acronyms import before_references
from chitragupta.core.draft.dossier._glossary import _GLOSSARY_TERM
from chitragupta.core.draft.citation_gate import blank_code, extract_citekeys_from_line, is_latex
from chitragupta.core.draft.registry import _apparatus, _symbols, _terms
from chitragupta.core.refusals import Conflict
from chitragupta.core.sentences import split as split_sentences

# Anchored on the closing bracket so a bare `(#id)` in prose is not one.
_MD_REFERENCE = re.compile(r"\]\(#([A-Za-z0-9][A-Za-z0-9._:-]*)\)")

_TEX_REFERENCE = re.compile(
    r"\\(?:eq|page|name|auto(?:page)?|[cC](?:page)?|labelc|name[cC])?ref\*?\{([^}]+)\}"
)

# A Pandoc `{#id}` or LaTeX label.
_MD_LABEL = re.compile(r"\{#([A-Za-z0-9][A-Za-z0-9._:-]*)\}")


_TEX_LABEL = re.compile(r"\\label\{([^}]+)\}")

# Case, punctuation and wrapping are ignored.
_NOT_WORD = re.compile(r"[^a-z0-9]+")


class RegistryProblems(Conflict):
    def __init__(self, problems: "list[tuple[str, str]]", outcome: str) -> None:
        lines = [f"  [{kind}] {message}" for kind, message in problems]
        super().__init__("\n".join(lines) + f"\n\n  {outcome}")
        self.problems = [list(problem) for problem in problems]


def registry_dir(book) -> Path:
    return spec.spec_dir(book) / "registries"


def _prose(text: str, *, latex: bool = False) -> str:
    """Drops the reference list and definition-shaped bullets, whose home is the glossary."""
    body = before_references(text, latex=latex)
    return "\n".join(line for line in body.splitlines() if not _GLOSSARY_TERM.match(line))


def claims(text: str, *, latex: bool = False) -> list[tuple[str, list[str]]]:
    """`latex` keeps a `.tex` citation between quotes from dropping out. Split per paragraph, so a
    sentence cannot swallow the heading above it and make one claim look like two.
    """
    found = []
    for paragraph in re.split(r"\n\s*\n", _prose(text, latex=latex)):
        for sentence in split_sentences(paragraph):
            citekeys = extract_citekeys_from_line(sentence, latex=latex)
            if citekeys:
                found.append((" ".join(sentence.split()), citekeys))
    return found


def claim_key(claim: str) -> str:
    return _NOT_WORD.sub(" ", claim.lower()).strip()


def _unique(values: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for value in values:
        seen.setdefault(value, None)
    return list(seen)


def references(text: str) -> list[str]:
    listed = [label.strip() for ids in _TEX_REFERENCE.findall(text) for label in ids.split(",")]
    return _unique(_MD_REFERENCE.findall(text) + [label for label in listed if label])


def labels(text: str) -> set[str]:
    return set(_MD_LABEL.findall(text)) | set(_TEX_LABEL.findall(text))


def _read_unit(book, unit_id: str, built: dict, anchors: dict[str, list[str]]) -> None:
    path = unit.draft_path(book, unit_id)
    text = overlay.read(path)
    _terms.read_unit(unit_id, path, built)
    _symbols.read_unit(unit_id, path, built)
    _apparatus.read_unit(unit_id, path, built)
    for claim, citekeys in claims(text, latex=is_latex(path)):
        built["claims"].append({"claim": claim, "unit": unit_id, "citekeys": citekeys})
    # A label or link shown in code is an example, not a definition or a reference.
    scannable = blank_code(text, latex=is_latex(path))
    for target in references(scannable):
        built["xrefs"].append({"from": unit_id, "target": target})
    for label in sorted(labels(scannable)):
        anchors.setdefault(label, []).append(unit_id)


def build(book, assume_accepted: frozenset[str] = frozenset()) -> dict:
    """Unaccepted units are named in `skipped`, so a reader can tell a half-book registry from a
    whole one.
    """
    outline = unit.outline(book)
    built = {
        "accepted": [],
        "skipped": [],
        "terms": [],
        "claims": [],
        "xrefs": [],
        "glossary": [],
        "no_glossary": [],
        "symbols": [],
        "math": [],
        "glossary_maths": [],
        "unnumbered": [],
        "apparatus": [],
        "titles": {},
        "solutions_title": next(
            (entry["title"] for entry in outline if entry["id"] == spec.SOLUTIONS_PAGE),
            "Solutions",
        ),
        "solutions_policy": unit.solutions_policy(book),
    }
    # Every outline id, so "see Chapter 1" resolves, less the generated pages and the reserved
    # parts, which get no label.
    unlabelled = (*spec.GENERATED, *spec.PARTS)
    anchors: dict[str, list[str]] = {
        entry["id"]: [] for entry in outline if entry["id"] not in unlabelled
    }
    # Only files are accepted; a section may be a heading inside a chapter file.
    for entry in unit.acceptance_units(book):
        # A front- or back-matter chapter prints no number, which the glossary's reference to its
        # defining unit depends on.
        if spec.matter(entry) in (spec.FRONT, spec.BACK):
            built["unnumbered"].append(entry["id"])
        built["titles"][entry["id"]] = entry["title"]
        state = unit.state(book, entry["id"])
        accepted = state == "accepted" or entry["id"] in assume_accepted
        built["accepted" if accepted else "skipped"].append(entry["id"])
    for unit_id in built["accepted"]:
        _read_unit(book, unit_id, built, anchors)
    for edge in built["xrefs"]:
        edge["resolves"] = edge["target"] in anchors
    built["anchors"] = sorted(anchors)
    built["labels"] = {label: units for label, units in anchors.items() if units}
    # After every unit, since a link may name a term a later unit defines.
    built["unresolved_symbols"] = _symbols.resolve(built)
    return built


def _repeats(rows: list[dict], key: str) -> dict[str, list[dict]]:
    """Only the keys more than one unit contributed to."""
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row[key], []).append(row)
    return {
        value: found for value, found in grouped.items() if len({row["unit"] for row in found}) > 1
    }


def _named(units: list[str]) -> str:
    return units[0] if len(units) == 1 else f"{', '.join(units[:-1])} and {units[-1]}"


def label_findings(built: dict) -> list[tuple[str, str]]:
    return [
        ("label", f"`{label}` is defined in {_named(units)}")
        for label, units in built["labels"].items()
        if len(units) > 1
    ]


def _unresolved(edge: dict) -> str:
    where = f"{edge['from']} points at `{edge['target']}`, "
    if edge["target"] in spec.PARTS:
        return where + (
            "a reserved part, which prints no page to link to: link to one of its chapters"
        )
    if edge["target"] in spec.GENERATED:
        return where + (
            "a page the assembler generates, which carries no label to link to: "
            "name the page in the text instead"
        )
    return where + "which no unit or outline entry defines"


def findings(built: dict) -> list[tuple[str, str]]:
    """Evidence for a human, never a verdict, so the caller exits 0."""
    found = _terms.findings(built) + _symbols.findings(built) + _apparatus.findings(built)
    found += label_findings(built)
    for rows in _repeats(
        [{**row, "key": claim_key(row["claim"])} for row in built["claims"]], "key"
    ).values():
        units = ", ".join(sorted({row["unit"] for row in rows}))
        found.append(("claim", f'the same claim is made in {units}: "{rows[0]["claim"]}"'))
    for edge in built["xrefs"]:
        if not edge["resolves"]:
            found.append(("xref", _unresolved(edge)))
    return found


def excerpt(book, unit_id: str) -> dict:
    """What the *other* accepted units settled, and the ids to point at. Deliberately not in
    `unit.contract`'s digest: it grows with every acceptance and would mark later units stale.
    """
    built = build(book)
    return {
        "terms": [row for row in built["terms"] if row["unit"] != unit_id],
        "symbols": [row for row in built["symbols"] if row["unit"] != unit_id and "key" in row],
        "anchors": built["anchors"],
    }
