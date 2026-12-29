"""Stable identity for an agenda item, and the section it anchors to. `item_id` is position-free: a
line-based id would rename every later item after an edit.
"""

from chitragupta.core.draft.dossier._sections import Section
from chitragupta.core.review import _ids


def item_id(aid: str, cls: str, section: str | None, citekey: str | None, span: str) -> str:
    """`span` is matched text, never a line number."""
    return _ids.finding_id(aid, cls, section or "", citekey or "", span)


def section_anchor(sections: list[Section], line: int | None) -> str | None:
    """None when there is no line or no heading covers it; neither is an error."""
    if line is None:
        return None
    for section in sections:
        if section.start <= line <= section.end:
            return section.title
    return None
