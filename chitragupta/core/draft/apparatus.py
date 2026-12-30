"""A textbook chapter's apparatus, and the solutions subsection under its exercises.

One matcher for `registry check`, `registry build --solutions` and `render --omit-solutions`, so
what is reported, collected and hidden is the same span.
"""

import re
from pathlib import Path

from chitragupta.core.draft.dossier_files import DossierError, dossier_dir
from chitragupta.core.draft.scope_md import recorded_genre
from chitragupta.core.markup import structure

OBJECTIVES = "objectives"
SUMMARY = "summary"
EXERCISES = "exercises"
SOLUTIONS = "solutions"

TEXTBOOK = "textbook-chapter"

DEEPEST = 4

_BOLD_OBJECTIVES = re.compile(r"^\*\*learning objectives", re.IGNORECASE)

_STARTS = (
    (OBJECTIVES, ("learning objectives", "objectives")),
    (SUMMARY, ("summary",)),
    (EXERCISES, ("exercises",)),
)

_SOLUTION_STARTS = ("solutions", "hints")


def _headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """`(index, level, lowercased text)` for every heading outside code."""
    return [
        (each.line - 1, each.level, each.text.strip().lower())
        for each in structure.read("\n".join(lines))
        if each.kind == "hash" and each.level <= DEEPEST
    ]


def _spans(lines: list[str]) -> list[tuple[int, int]]:
    """Every solutions subsection, in order: a chapter may hold more than one Exercises section."""
    headings = _headings(lines)
    found: list[tuple[int, int]] = []
    exercises_level = None
    for position, (index, level, text) in enumerate(headings):
        if exercises_level is not None and level <= exercises_level:
            exercises_level = None
        if text.startswith(EXERCISES):
            exercises_level = level
            continue
        opens = exercises_level == level - 1 and text.startswith(_SOLUTION_STARTS)
        if opens and not (found and index < found[-1][1]):
            found.append((index, _span_end(headings[position + 1 :], level, len(lines))))
    return found


def _span_end(rest: "list[tuple[int, int, str]]", level: int, total: int) -> int:
    """The next heading as high, unless it is a sibling Solutions or Hints heading, which joins the
    span.
    """
    for index, depth, text in rest:
        if depth < level or (depth == level and not text.startswith(_SOLUTION_STARTS)):
            return index
    return total


def is_textbook(draft: Path) -> bool:
    """The only kind whose solutions a book moves or hides."""
    if Path(draft).suffix != ".md":
        return False
    try:
        return recorded_genre(dossier_dir(Path(draft))) == TEXTBOOK
    except DossierError:
        return False


def solutions_span(text: str) -> tuple[int, int] | None:
    """The first span, 0-based, `[start, end)`. Only a heading inside an Exercises section counts:
    elsewhere a "Solutions to ..." heading is prose, and hiding it would cut prose.
    """
    spans = _spans(text.splitlines())
    return spans[0] if spans else None


def pieces(text: str) -> set[str]:
    lines = text.splitlines()
    found = set()
    for _, _, heading in _headings(lines):
        for piece, starts in _STARTS:
            if heading.startswith(starts):
                found.add(piece)
    code = structure.code_rows("\n".join(lines))
    if any(_BOLD_OBJECTIVES.match(line) for row, line in enumerate(lines, 1) if row not in code):
        found.add(OBJECTIVES)
    if _spans(lines):
        found.add(SOLUTIONS)
    return found


def unanswered(text: str) -> int:
    """Exercises sections with no solutions subsection directly under them."""
    count, open_level, answered = 0, None, True
    for _, level, heading in _headings(text.splitlines()):
        if open_level is not None and level <= open_level:
            count, open_level = count + (not answered), None
        if heading.startswith(EXERCISES):
            open_level, answered = level, False
        elif open_level == level - 1 and heading.startswith(_SOLUTION_STARTS):
            answered = True
    return count + (open_level is not None and not answered)


def _cut(lines: list[str], spans: list[tuple[int, int]]) -> tuple[list[str], list[list[str]]]:
    """The lines outside every span, and each span's body without its heading."""
    kept, bodies, start = [], [], 0
    for begin, end in spans:
        kept += lines[start:begin]
        bodies.append(lines[begin + 1 : end])
        start = end
    return kept + lines[start:], bodies


def _joined(bodies: list[list[str]]) -> list[str]:
    return "\n\n".join("\n".join(body).strip("\n") for body in bodies).splitlines()


def marked(text: str, begin: str, end: str) -> str | None:
    """Every solutions heading is dropped and the bodies put, in order, between one `begin` and one
    `end` line where the last span stood; None when there is no span. The bodies stay in the
    chapter, so a converter still sees one document.
    """
    lines = text.splitlines()
    spans = _spans(lines)
    if not spans:
        return None
    kept, bodies = _cut(lines, spans)
    at = spans[-1][0] - sum(stop - start for start, stop in spans[:-1])
    block = ["", begin, "", *_joined(bodies), "", end, ""]
    return "\n".join(kept[:at] + block + kept[at:]) + "\n"


def without_solutions(text: str) -> str:
    lines = text.splitlines()
    spans = _spans(lines)
    if not spans:
        return text
    kept, _ = _cut(lines, spans)
    return "\n".join(kept) + ("\n" if text.endswith("\n") else "")


def solutions_body(text: str) -> str | None:
    spans = _spans(text.splitlines())
    if not spans:
        return None
    _, bodies = _cut(text.splitlines(), spans)
    return "\n".join(_joined(bodies)) + "\n"
