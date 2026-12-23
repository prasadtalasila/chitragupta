"""Stable identity for an agenda item, and the section it anchors to. `item_id` is position-free: a
line-based id would rename every later item after an edit.
"""

import hashlib

from chitragupta.core.draft.dossier._sections import Section


def item_id(aid: str, cls: str, section: str | None, citekey: str | None, span: str) -> str:
    """`span` is matched text, never a line number."""
    digest = hashlib.sha256(
        f"{aid}\x00{cls}\x00{section or ''}\x00{citekey or ''}\x00{span}".encode()
    )
    return digest.hexdigest()[:12]


def section_anchor(sections: list[Section], line: int | None) -> str | None:
    """None when there is no line or no heading covers it; neither is an error."""
    if line is None:
        return None
    for section in sections:
        if section.start <= line <= section.end:
            return section.title
    return None
