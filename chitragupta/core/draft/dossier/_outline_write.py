"""`outline.md` written from sections a person declared in a form."""

from typing import TypedDict

from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._create import _OUTLINE_TEMPLATE
from chitragupta.core.draft.dossier._outline import parse


class NewSection(TypedDict):
    heading: str
    brief: str
    claims: list[str]
    queries: list[str]


def _line(text: str) -> str:
    return " ".join(text.split())


def outline_text(sections: list[NewSection]) -> str:
    parts = [_OUTLINE_TEMPLATE]
    for section in sections:
        lines = [f"## {_line(section['heading'])}", ""]
        if _line(section["brief"]):
            lines.append(f"brief: {_line(section['brief'])}")
        lines.extend(f"claim: {_line(claim)}" for claim in section["claims"] if _line(claim))
        queries = [_line(query) for query in section["queries"] if _line(query)]
        if queries:
            lines.extend(["queries:", *(f"- {query}" for query in queries)])
        parts.append("\n".join(lines) + "\n\n")
    return "".join(parts)


def checked_outline(sections: list[NewSection]) -> str:
    """The outline text, or a `DossierError` naming what is wrong with it."""
    text = outline_text(sections)
    outline = parse(text)
    problems = [f"{item.heading}: {item.problem}" for item in outline.problems]
    if len(outline.sections) != len(sections):
        problems.append("every section needs its own non-empty, distinct heading")
    if problems:
        raise DossierError("The outline is not usable. " + "; ".join(problems) + ".")
    return text
