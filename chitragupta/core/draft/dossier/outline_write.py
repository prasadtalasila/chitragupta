"""`outline.md` written from sections a person declared in a form."""

from typing import TypedDict

from chitragupta.core.draft.dossier_files import DossierError
from chitragupta.core.draft.dossier._create import _OUTLINE_TEMPLATE
from chitragupta.core.draft.dossier._outline import parse
from chitragupta.core.wording import one_line


class NewSection(TypedDict):
    heading: str
    brief: str
    claims: list[str]
    queries: list[str]


def outline_text(sections: list[NewSection]) -> str:
    parts = [_OUTLINE_TEMPLATE]
    for section in sections:
        lines = [f"## {one_line(section['heading'])}", ""]
        if one_line(section["brief"]):
            lines.append(f"brief: {one_line(section['brief'])}")
        lines.extend(f"claim: {one_line(claim)}" for claim in section["claims"] if one_line(claim))
        queries = [one_line(query) for query in section["queries"] if one_line(query)]
        if queries:
            lines.extend(["queries:", *(f"- {query}" for query in queries)])
        parts.append("\n".join(lines) + "\n\n")
    return "".join(parts)


def checked_outline(sections: list[NewSection]) -> str:
    """Raises `DossierError` naming what is wrong with it."""
    text = outline_text(sections)
    outline = parse(text)
    problems = [f"{item.heading}: {item.problem}" for item in outline.problems]
    if len(outline.sections) != len(sections):
        problems.append("every section needs its own non-empty, distinct heading")
    if problems:
        raise DossierError("The outline is not usable. " + "; ".join(problems) + ".")
    return text
