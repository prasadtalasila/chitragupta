"""The lines of the section a round of feedback is about."""

from chitragupta.core.draft.draft_diff._sections import cuts
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.wording import one_line


def lines_of(text: str, suffix: str, title: str | None, line: int | None) -> tuple[int, int]:
    """Lines from 1, subsections included; `None` is the text above the first section."""
    found, last = cuts(text, suffix), len(text.split("\n"))
    if title is None:
        return 1, found[0].line - 1 if found else last
    named = [cut for cut in found if one_line(cut.title) == one_line(title)]
    if not named:
        titles = ", ".join(cut.title for cut in found)
        there = f"Its sections are: {titles}." if found else "The draft has no sections."
        raise UsageRefused(f'No section is titled "{title}". {there}')
    chosen = named if len(named) == 1 else [cut for cut in named if cut.line == line]
    if not chosen:
        places = " and ".join(str(cut.line) for cut in named)
        raise UsageRefused(
            f'"{title}" heads several sections, at lines {places}. Give `line` as well.'
        )
    start = chosen[0]
    after = (cut.line - 1 for cut in found if cut.line > start.line and cut.level <= start.level)
    return start.line, next(after, last)
