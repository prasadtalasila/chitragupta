"""The lines of the section a round of feedback is about."""

from chitragupta.core.draft.draft_diff._sections import cuts
from chitragupta.core.refusals import UsageRefused


class SectionRefused(UsageRefused):
    """The handoff names no one section of the draft."""


def _folded(title: str) -> str:
    return " ".join(title.split())


def lines_of(text: str, suffix: str, title: str | None, line: int | None) -> tuple[int, int]:
    """Its first and last line, from 1, its subsections included; `None` is
    the text above the first section."""
    found, last = cuts(text, suffix), len(text.split("\n"))
    if title is None:
        return 1, found[0].line - 1 if found else last
    named = [cut for cut in found if _folded(cut.title) == _folded(title)]
    if not named:
        titles = ", ".join(cut.title for cut in found)
        there = f"Its sections are: {titles}." if found else "The draft has no sections."
        raise SectionRefused(f'No section is titled "{title}". {there}')
    chosen = named if len(named) == 1 else [cut for cut in named if cut.line == line]
    if not chosen:
        places = " and ".join(str(cut.line) for cut in named)
        raise SectionRefused(
            f'"{title}" heads several sections, at lines {places}. Give `line` as well.'
        )
    start = chosen[0]
    after = (cut.line - 1 for cut in found if cut.line > start.line and cut.level <= start.level)
    return start.line, next(after, last)
