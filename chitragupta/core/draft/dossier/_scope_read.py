"""Which of the fields `fill_scope` sets hold a real value in `scope.md`."""

import re
from pathlib import Path

from chitragupta.core.draft.dossier._argument import _fields, _header, _items
from chitragupta.core.draft.dossier._scope_fill import _FIELDS, _SECTIONS
from chitragupta.core.draft.style_language import language_of

_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def _section_filled(text: str, heading: str) -> bool:
    pattern = rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)"
    found = re.search(pattern, text, re.DOTALL | re.MULTILINE)
    return bool(found and _COMMENT.sub("", found.group(1)).strip())


def filled_fields(text: str, draft: Path) -> set[str]:
    found = {name for name, heading in _SECTIONS.items() if _section_filled(text, heading)}
    header = _fields(_header(text))

    def held(key: str) -> list[str]:
        value, sub = header.get(key, ("", []))
        return _items(value, sub)

    found |= {name for name, key in _FIELDS.items() if held(key)}
    found |= {name for name in ("key_terms", "objections") if held(name)}
    if language_of(draft) is not None:
        found.add("language")
    return found
