"""A textbook chapter's apparatus: objectives, summary, exercises and the
`### Solutions and hints` subsection under its exercises (#1139).

One matcher for `registry check`, `registry build --solutions` and
`render --omit-solutions`, so what is reported, collected and hidden is
the same span.
"""

import re
from pathlib import Path

from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier._sections import _prose_lines

OBJECTIVES = "objectives"
SUMMARY = "summary"
EXERCISES = "exercises"
SOLUTIONS = "solutions"

TEXTBOOK = "textbook-chapter"

_HEADING = re.compile(r"^(#{1,4})\s+(.*?)\s*$")

_BOLD_OBJECTIVES = re.compile(r"^\*\*learning objectives", re.IGNORECASE)

_STARTS = (
    (OBJECTIVES, ("learning objectives", "objectives")),
    (SUMMARY, ("summary",)),
    (EXERCISES, ("exercises",)),
)

_SOLUTION_STARTS = ("solutions", "hints")


def _headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """`(index, level, lowercased text)` for every heading outside code."""
    found = []
    for number, line in _prose_lines(lines):
        match = _HEADING.match(line)
        if match:
            found.append((number - 1, len(match.group(1)), match.group(2).lower()))
    return found


def _span(lines: list[str]) -> tuple[int, int] | None:
    headings = _headings(lines)
    exercises_level = None
    for position, (index, level, text) in enumerate(headings):
        if exercises_level is not None and level <= exercises_level:
            exercises_level = None
        if text.startswith(EXERCISES):
            exercises_level = level
            continue
        if exercises_level == level - 1 and text.startswith(_SOLUTION_STARTS):
            later = [other for other, depth, _ in headings[position + 1 :] if depth <= level]
            return index, later[0] if later else len(lines)
    return None


def is_textbook(draft: Path) -> bool:
    """Whether `draft` is a Markdown unit whose dossier says it is a
    textbook chapter: the only kind whose solutions a book moves or hides."""
    if Path(draft).suffix != ".md":
        return False
    try:
        return dossier.recorded_genre(dossier.dossier_dir(Path(draft))) == TEXTBOOK
    except dossier.DossierError:
        return False


def solutions_span(text: str) -> tuple[int, int] | None:
    """The 0-based line range `[start, end)` of the solutions subsection.

    Only a heading inside an Exercises section counts: elsewhere a
    "Solutions to ..." heading is prose, and hiding it would cut prose.
    """
    return _span(text.splitlines())


def pieces(text: str) -> set[str]:
    lines = text.splitlines()
    found = set()
    for _, _, heading in _headings(lines):
        for piece, starts in _STARTS:
            if heading.startswith(starts):
                found.add(piece)
    if any(_BOLD_OBJECTIVES.match(line) for _, line in _prose_lines(lines)):
        found.add(OBJECTIVES)
    if _span(lines) is not None:
        found.add(SOLUTIONS)
    return found


def without_solutions(text: str) -> str:
    lines = text.splitlines()
    span = _span(lines)
    if span is None:
        return text
    kept = lines[: span[0]] + lines[span[1] :]
    return "\n".join(kept) + ("\n" if text.endswith("\n") else "")


def solutions_body(text: str) -> str | None:
    lines = text.splitlines()
    span = _span(lines)
    if span is None:
        return None
    return "\n".join(lines[span[0] + 1 : span[1]]).strip("\n") + "\n"
