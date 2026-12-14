"""Which of the fields `fill_scope` sets hold a real value in `scope.md`."""

import re
from pathlib import Path

from chitragupta.core.draft.dossier._scope_fill import _FIELDS, _SECTIONS
from chitragupta.core.draft.style_language import language_of

_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_LISTS = ("key_terms", "objections")


def _section_filled(text: str, heading: str) -> bool:
    pattern = rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)"
    found = re.search(pattern, text, re.DOTALL | re.MULTILINE)
    return bool(found and _COMMENT.sub("", found.group(1)).strip())


def _field_filled(text: str, key: str) -> bool:
    return bool(re.search(rf"^- {re.escape(key)}:[ \t]*\S", text, re.MULTILINE))


def _list_filled(text: str, key: str) -> bool:
    return bool(re.search(rf"^- {re.escape(key)}:\n  - ", text, re.MULTILINE))


def filled_fields(text: str, draft: Path) -> set[str]:
    found = {name for name, heading in _SECTIONS.items() if _section_filled(text, heading)}
    found |= {name for name, key in _FIELDS.items() if _field_filled(text, key)}
    found |= {name for name in _LISTS if _list_filled(text, name)}
    if language_of(draft) is not None:
        found.add("language")
    return found
