"""What a person filled in `scope.md`, without the template's comments."""

import re
from pathlib import Path

from chitragupta.core.markup.structure import COMMENT
from chitragupta.core.draft.dossier._argument import _fields, _header, _items
from chitragupta.core.draft.dossier._scope_fill import _FIELDS, _SECTIONS
from chitragupta.core.draft.style.language import language_of


def uncommented(text: str) -> str:
    return COMMENT.sub("", text).strip()


def section_text(text: str, heading: str) -> str:
    """`""` when it is missing or unfilled."""
    pattern = rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)"
    found = re.search(pattern, text, re.DOTALL | re.MULTILINE)
    return uncommented(found.group(1)) if found else ""


def reader_text(text: str) -> str:
    """Who the draft is for: what stands above the words that reader knows."""
    return re.split(r"^###[ \t]", section_text(text, "Reader"), maxsplit=1, flags=re.MULTILINE)[
        0
    ].strip()


def filled_fields(text: str, draft: Path) -> set[str]:
    found = {name for name, heading in _SECTIONS.items() if section_text(text, heading)}
    if not reader_text(text):
        found.discard("reader")
    header = _fields(_header(text))

    def held(key: str) -> list[str]:
        value, sub = header.get(key, ("", []))
        return _items(value, sub)

    found |= {name for name, key in _FIELDS.items() if held(key)}
    found |= {name for name in ("key_terms", "objections") if held(name)}
    if language_of(draft) is not None:
        found.add("language")
    return found
