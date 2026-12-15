"""Acronyms the carried text uses that the target, with the carry in place,
never expands, or expands only after that use. A warning and a checklist
line, never a refusal: whether to expand is the author's call.

An acronym is checked when either draft treats it as one to expand (it
expands it in prose, or its glossary defines it) and the vocabulary does
not list it as needing no expansion."""

import re
from pathlib import Path

from chitragupta.core.draft import acronyms, citation_gate
from chitragupta.core.draft.carry.selection import lines_of
from chitragupta.core.draft.dossier import glossary_terms
from chitragupta.core.draft.render_output._tables import line_of


def carried_span(old_target: str, at: int, text: str, new_target: str) -> tuple[int, int]:
    """Where the carried text sits in the composed target, by offset."""
    body = text.rstrip("\r\n")
    start = new_target.index(body, len("".join(lines_of(old_target)[:at])))
    return start, start + len(body)


def _first_use(text: str, acronym: str, span: tuple[int, int]) -> int | None:
    found = re.compile(rf"\b{re.escape(acronym)}s?\b").search(text, *span)
    return None if found is None else found.start()


def _checked(drafts: tuple[Path, Path], source: str, defined: dict[str, int]) -> list[str]:
    glossaries = {**glossary_terms(drafts[0]), **glossary_terms(drafts[1])}
    named = {*acronyms.suggest(glossaries), *acronyms.definitions(source), *defined}
    return sorted(named - set(acronyms.load_vocabulary()))


def warnings(
    drafts: tuple[Path, Path], source: str, new_target: str, span: tuple[int, int]
) -> list[str]:
    target = citation_gate._blank_code(new_target)
    defined = acronyms.definitions(target)
    found = []
    for acronym in _checked(drafts, citation_gate._blank_code(source), defined):
        used = _first_use(target, acronym, span)
        if used is None:
            continue
        if acronym not in defined:
            found.append(
                f"The carried text uses {acronym}, which the target never expands as "
                f'"Name ({acronym})"; expand it at its first use.'
            )
        elif used < defined[acronym]:
            found.append(
                f"The carried text uses {acronym} at line {line_of(target, used)}, before the "
                f"target first expands it at line {line_of(target, defined[acronym])}; move the "
                "expansion to the first use."
            )
    return found
