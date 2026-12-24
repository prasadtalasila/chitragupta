"""The index's term table, `index-terms.json`, read by the pandoc filter and `_index_finish.py`.

An id is a hash of the term's key, not a position, so an earlier rendered chapter's entry names the
same term or nothing. A bad `index.toml` refuses the build, listing every problem.
"""

import hashlib
import json
import re
import string

from chitragupta.core.draft.registry._terms import _TRAILING_ABBREVIATION, term_key
from chitragupta.core.draft.registry._index_toml import settings

TERMS_JSON = "index-terms.json"

_EDGES = string.punctuation + "\u201c\u201d\u2018\u2019\u00ab\u00bb"

# A trailing "(DT)" gets a "see" entry. Capitals and digits only (a plural `s` allowed), so "(also
# called X)" is not one.
_ABBREVIATION = re.compile(r"\(([A-Z][A-Z0-9&/]*s?)\)$")

_TERM_LISTS = ("variants", "restrict", "always", "see_also")


def term_id(key: str) -> str:
    """Stable across rebuilds."""
    return "t" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]


def spelling(text: str) -> str:
    """Must agree word for word with how `assets/pandoc/index_terms.lua` tokenises prose, or a term
    never matches.
    """
    words = []
    for raw in text.split():
        for part in re.split(r"[-\u2013\u2014]", re.sub(r"[\u2019']s$", "", raw)):
            word = part.strip(_EDGES)
            if word:
                words.append(word.lower())
    return " ".join(words)


def _glossary_terms(rows: "list[dict]") -> "dict[str, dict]":
    """Term key -> its glossary form, the chapters defining it in outline order, and its
    abbreviation if any.
    """
    terms: dict[str, dict] = {}
    for row in rows:
        entry = terms.setdefault(
            term_key(row["term"]),
            {
                "glossary": _TRAILING_ABBREVIATION.sub("", row["term"]),
                "defined_in": [],
                "abbreviation": None,
            },
        )
        abbreviation = _ABBREVIATION.search(row["term"])
        if abbreviation and entry["abbreviation"] is None:
            entry["abbreviation"] = abbreviation.group(1)
        if row["unit"] not in entry["defined_in"]:
            entry["defined_in"].append(row["unit"])
    return terms


def _names(doc: dict) -> "list[tuple[str, str]]":
    names = [(table, name) for table in _TERM_LISTS + ("print",) for name in doc.get(table, {})]
    names += [(name, term) for name in ("drop",) for term in doc.get(name, {}).get("terms", [])]
    names += [
        ("see_also", term) for targets in doc.get("see_also", {}).values() for term in targets
    ]
    names += [("parent", term) for children in doc.get("parent", {}).values() for term in children]
    names += [("see", target) for target in doc.get("see", {}).values()]
    return names


def _reference_problems(doc: dict, glossary: dict, accepted: "list[str]") -> "list[str]":
    added = {term_key(term) for term in doc.get("add", {}).get("terms", [])}
    known = set(glossary) | added
    dropped = {term_key(term) for term in doc.get("drop", {}).get("terms", [])}
    problems = [
        f'`[{table}]` names "{name}", which is in no glossary and not in `[add]`.'
        for table, name in _names(doc)
        if term_key(name) not in known
    ]
    problems += [
        f'`[add]` term "{term}" is already a glossary term.'
        for term in doc.get("add", {}).get("terms", [])
        if term_key(term) in glossary
    ]
    problems += [
        f'`[always]` names chapter "{chapter}" for "{name}", which is not an accepted unit.'
        for name, chapters in doc.get("always", {}).items()
        for chapter in chapters
        if chapter not in accepted
    ]
    indexed = known - dropped
    problems += [
        f'`[see]` source "{source}" is an indexed term; a see entry has no page numbers of its own.'
        for source in doc.get("see", {})
        if term_key(source) in indexed
    ]
    problems += [
        f'`[parent]` child "{child}" is dropped.'
        for children in doc.get("parent", {}).values()
        for child in children
        if term_key(child) in dropped
    ]
    parents = {term_key(name) for name in doc.get("parent", {})}
    problems += [
        f'`[parent_only]` names "{name}", which is not a `[parent]`.'
        for name in doc.get("parent_only", {})
        if term_key(name) not in parents
    ]
    problems += [
        f'`[{table}]` "{name}": "{text}" leaves no word to match.'
        for table in ("variants", "restrict")
        for name, texts in doc.get(table, {}).items()
        for text in texts
        if not spelling(text)
    ]
    return problems


def _target_problems(doc: dict, unholdable: "set[str]") -> "list[str]":
    targets = [("see", target) for target in doc.get("see", {}).values()]
    targets += [("see_also", t) for names in doc.get("see_also", {}).values() for t in names]
    return [
        f'`[{table}]` target "{target}" is dropped or has no plain spelling, '
        "so it has no entry to point at."
        for table, target in targets
        if term_key(target) in unholdable
    ]


def _parent_only(doc: dict) -> "list[str]":
    wanted = {term_key(name) for name in doc.get("parent_only", {})}
    return sorted(name for name in doc.get("parent", {}) if term_key(name) in wanted)


def _spellings(key: str, doc: dict) -> "list[str]":
    """Its `[restrict]` phrases alone, or its own key (unless it holds maths) and its
    `[variants]`.
    """
    restrict = _keyed(doc, "restrict").get(key)
    if restrict:
        return sorted({spelling(phrase) for phrase in restrict})
    own = [] if "`" in key or "$" in key else [key]
    return sorted({spelling(text) for text in own + _keyed(doc, "variants").get(key, [])})


def _keyed(doc: dict, table: str) -> dict:
    return {term_key(name): value for name, value in doc.get(table, {}).items()}


def _clash_problems(spellings: "dict[str, list[str]]") -> "list[str]":
    owner: dict[str, str] = {}
    problems = []
    for key, texts in sorted(spellings.items()):
        for text in texts:
            if text in owner:
                problems.append(f'"{text}" is a spelling of both "{owner[text]}" and "{key}".')
            owner[text] = key
    return problems


def _entry(key: str, base: dict, doc: dict, linked: dict) -> dict:
    symbols = [symbol for unit in base["defined_in"] for symbol in linked.get((unit, key), [])]
    return {
        "key": key,
        "glossary": base["glossary"],
        "defined_in": base["defined_in"],
        "always": _keyed(doc, "always").get(key, []),
        "symbols": list(dict.fromkeys(symbols)),
        "print": _keyed(doc, "print").get(key),
        "parents": sorted(
            parent
            for parent, children in doc.get("parent", {}).items()
            if key in {term_key(child) for child in children}
        ),
    }


def _shared_abbreviations(doc: dict, glossary: dict, indexed: "set[str]") -> "list[str]":
    """Reported, never settled here: which term an abbreviation sends a reader to is the author's."""
    owners: dict[str, list[str]] = {}
    for key in sorted(indexed):
        abbreviation = glossary[key]["abbreviation"]
        if abbreviation and term_key(abbreviation) not in indexed:
            owners.setdefault(abbreviation, []).append(key)
    settled = {term_key(source) for source in doc.get("see", {})}
    return [
        f'"{abbreviation}" abbreviates {", ".join(f'"{key}"' for key in keys[:-1])} and '
        f'"{keys[-1]}": name the one a reader is sent to under `[see]`, as '
        f'`"{abbreviation}" = "{keys[-1]}"`.'
        for abbreviation, keys in sorted(owners.items())
        if len(keys) > 1 and term_key(abbreviation) not in settled
    ]


def _see(doc: dict, glossary: dict, indexed: "set[str]") -> "dict[str, str]":
    see = {
        base["abbreviation"]: term_id(key)
        for key, base in glossary.items()
        if key in indexed and base["abbreviation"] and term_key(base["abbreviation"]) not in indexed
    }
    see.update({source: term_id(term_key(target)) for source, target in doc.get("see", {}).items()})
    return dict(sorted(see.items()))


def table(
    rows: "list[dict]", linked: dict, accepted: "list[str]", doc: dict
) -> "tuple[dict, list[str]]":
    """Also returns every problem that refuses it. `linked` maps `(unit, term key)` to symbols."""
    glossary = _glossary_terms(rows)
    problems = _reference_problems(doc, glossary, accepted)
    for term in doc.get("add", {}).get("terms", []):
        glossary.setdefault(
            term_key(term), {"glossary": term, "defined_in": [], "abbreviation": None}
        )
    dropped = {term_key(term) for term in doc.get("drop", {}).get("terms", [])}
    indexed = set(glossary) - dropped
    spellings = {key: _spellings(key, doc) for key in sorted(indexed)}
    problems += _clash_problems(spellings) + _shared_abbreviations(doc, glossary, indexed)
    problems += _target_problems(doc, dropped | {key for key in indexed if not spellings[key]})
    terms = {
        term_id(key): {**_entry(key, glossary[key], doc, linked), "spellings": spellings[key]}
        for key in sorted(indexed)
        if spellings[key]
    }
    return {
        **settings(doc),
        "terms": terms,
        "see": _see(doc, glossary, indexed),
        "see_also": {
            term_id(term_key(name)): sorted(term_id(term_key(target)) for target in targets)
            for name, targets in sorted(doc.get("see_also", {}).items())
        },
        "parent_only": _parent_only(doc),
        "not_indexable": sorted(key for key in indexed if not spellings[key]),
        "dropped": sorted(dropped),
    }, problems


def dumps(data: dict) -> str:
    """Sorted, so a rebuild over unchanged units is byte-identical."""
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
