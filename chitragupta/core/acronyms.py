"""The acronym vocabulary a genre skill drafts from: the vendored floor merged with an optional user
file, the user winning on a shared key.
"""

import re
import tomllib
from pathlib import Path

from chitragupta.core import config, events, results
from chitragupta.core.markup import structure


def _load(path: Path) -> dict[str, str]:
    """`{}` when it is absent or unreadable. An unreadable file is skipped with one stderr note: the
    vocabulary is an aid, and several callers' stdout is parsed.
    """
    if not path.is_file():
        return {}
    try:
        with path.open("rb") as handle:
            parsed = tomllib.load(handle)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, OSError) as exc:
        if results.once(("acronyms skipped", path)):
            events.note(
                f"  [note] acronym file skipped, it could not be parsed as TOML: {path}: {exc}"
            )
        return {}
    # A non-string value is dropped, not raised, so one bad entry does not cost the vocabulary.
    return {k: v for k, v in parsed.items() if isinstance(v, str)}


def load_vocabulary() -> dict[str, str]:
    vendored = _load(config.ACRONYMS_DEFAULT_PATH)
    if config.ACRONYMS_PATH == config.ACRONYMS_DEFAULT_PATH:
        return vendored
    user = _load(config.ACRONYMS_PATH)
    return {**vendored, **user}


# "DTaaS" matches, "Connector" does not.
_LOOKS_LIKE_AN_ACRONYM = re.compile(r"^[A-Z]{2,}[A-Za-z]*$")

# The commoner glossary shape, "Digital twin (DT)". The name captured is the terse phrase, as a
# vocabulary value must be.
_PARENTHETICAL_ACRONYM = re.compile(r"^(?P<name>.+?)\s*\((?P<acronym>[A-Z]{2,6})\)$")


def _candidate(term: str, definition: str) -> tuple[str, str] | None:
    if _LOOKS_LIKE_AN_ACRONYM.match(term):
        return term, definition
    match = _PARENTHETICAL_ACRONYM.match(term)
    if match:
        return match.group("acronym"), match.group("name").strip()
    return None


def suggest(glossary: dict[str, str]) -> dict[str, str]:
    """Entries that look like an acronym and aren't in the vocabulary yet. Takes a parsed glossary
    rather than a draft path: the dossier module imports this one, so importing it would be a cycle.
    """
    vocabulary = load_vocabulary()
    candidates = {}
    for term, definition in glossary.items():
        found = _candidate(term, definition)
        if found is None:
            continue
        acronym, expansion = found
        if acronym not in vocabulary:
            candidates[acronym] = expansion
    return candidates


def stale_expansions(glossary: dict[str, str]) -> dict[str, tuple[str, str]]:
    """`{acronym: (glossary's expansion, vocabulary's expansion)}`, compared case-insensitively with
    trailing punctuation stripped. Advisory.
    """
    vocabulary = load_vocabulary()
    stale = {}
    for term, definition in glossary.items():
        found = _candidate(term, definition)
        if found is None:
            continue
        acronym, expansion = found
        if acronym not in vocabulary:
            continue
        recorded = vocabulary[acronym].strip().rstrip(".").lower()
        seen = expansion.strip().rstrip(".").lower()
        if recorded != seen:
            stale[acronym] = (expansion.strip(), vocabulary[acronym])
    return stale


# `(?:-[a-z]+)*` keeps "Mock-up" whole, or `--apply` would write "Interface" as an FMI expansion;
# lowercase only after the hyphen.
_BODY_ACRONYM = re.compile(
    r"(?P<name>(?:\b[A-Z][a-z]+(?:-[a-z]+)*[\s-]){1,5})\((?P<acronym>[A-Z]{2,6})\)"
)


def before_references(text: str, *, latex: bool = False) -> str:
    """Without the reference list and what follows it: a venue's abbreviation is not the draft's
    own. A LaTeX draft's list is its bibliography's to print.
    """
    found = None if latex else structure.references(text)
    return text if found is None else "".join(text.splitlines(keepends=True)[: found[0]])


def body_candidates(text: str, *, latex: bool = False) -> dict[str, str]:
    """In `dossier.glossary_terms()`'s shape. Text from the references heading on is excluded, and a
    hard wrap is collapsed so a wrapped name is not truncated. First occurrence wins; applied only
    by a human's `--apply`.
    """
    text = before_references(text, latex=latex)
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    found: dict[str, str] = {}
    seen: set[str] = set()
    for match in _BODY_ACRONYM.finditer(text):
        acronym = match.group("acronym")
        if acronym in seen:
            continue
        seen.add(acronym)
        name = match.group("name").strip()
        found[f"{name} ({acronym})"] = name
    return found


def definitions(text: str) -> dict[str, int]:
    """By the offset of its first expansion; a hard wrap inside the name is read as a space."""
    flat = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    found: dict[str, int] = {}
    for match in _BODY_ACRONYM.finditer(flat):
        found.setdefault(match.group("acronym"), match.start())
    return found
