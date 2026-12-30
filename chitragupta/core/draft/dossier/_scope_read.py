"""What a person filled in `scope.md`, without the template's comments."""

from pathlib import Path

from chitragupta.core.draft.dossier._argument import _items
from chitragupta.core.draft.dossier.known_words import reader_text
from chitragupta.core.draft.dossier.scope_fill import _FIELDS, _SECTIONS
from chitragupta.core.draft.scope_md import fields, language_of
from chitragupta.core.draft.scope_sections import section_text


def filled_fields(text: str, draft: Path) -> set[str]:
    found = {name for name, heading in _SECTIONS.items() if section_text(text, heading)}
    if not reader_text(text):
        found.discard("reader")
    header = fields(text)

    def held(key: str) -> list[str]:
        value, sub = header.get(key, ("", []))
        return _items(value, sub)

    found |= {name for name, key in _FIELDS.items() if held(key)}
    found |= {name for name in ("key_terms", "objections") if held(name)}
    if language_of(draft) is not None:
        found.add("language")
    return found
