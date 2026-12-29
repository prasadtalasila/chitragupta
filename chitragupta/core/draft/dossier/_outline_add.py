"""Queries and picks inserted into `outline.md`'s text. Lines are only ever inserted, so a claim or
a brief a person wrote cannot change.
"""

import re
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft.dossier_files import OUTLINE_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._outline import Pick, parse
from chitragupta.core.failures import decoded
from chitragupta.core.refusals import Conflict, NotFound

TWICE = "`{heading}` is in the outline twice. Rename one of them first."
OPEN_COMMENT = "A comment in the outline section `{heading}` is never closed. Close it first."
ABSENT = "The outline has no section `{heading}`."
_HEADING = re.compile(r"^(#{2,6})\s+(.*?)\s*$")


class Added(NamedTuple):
    text: str
    # The lines inserted.
    queries: list[str]
    picks: list[str]


def pick_line(pick: Pick) -> str:
    page = "?" if pick.page is None else str(pick.page)
    return f"- `{pick.citekey}`, p. {page}: {pick.span}"


# `read_text` and `write_text` would translate a CRLF outline's line ends.
def read_outline(path: Path) -> str:
    return decoded(path.read_bytes(), path)


def existing_outline(draft: Path) -> Path:
    outline = dossier_dir(draft) / OUTLINE_MD
    if not outline.is_file():
        raise NotFound(f"No {OUTLINE_MD} in {draft_relpath(outline.parent)}.")
    return outline


def _live(lines: list[str]) -> list[str]:
    """Each line without its ending, blank where it is inside a comment, as the parser reads it."""
    found, commented = [], False
    for line in lines:
        stripped = line.strip()
        if commented or stripped.startswith("<!--"):
            commented = "-->" not in (stripped if commented else stripped[4:])
            found.append("")
        else:
            found.append(line.rstrip())
    return found


def _section(live: list[str], heading: str) -> tuple[int, int]:
    """The lines from the heading to the next one."""
    headings = [
        (at, match.group(2)) for at, line in enumerate(live) if (match := _HEADING.match(line))
    ]
    places = [n for n, (_, found) in enumerate(headings) if found == heading]
    if not places:
        raise NotFound(ABSENT.format(heading=heading))
    if len(places) > 1:
        raise Conflict(TWICE.format(heading=heading))
    after = places[0] + 1
    return headings[places[0]][0], headings[after][0] if after < len(headings) else len(live)


def _ending(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def _inserted(text: str, heading: str, label: str, entries: list[str]) -> str:
    if not entries:
        return text
    lines = text.splitlines(keepends=True)
    live = _live(lines)
    start, end = _section(live, heading)
    labels = [at for at in range(start + 1, end) if live[at].lower() == label]
    if labels:
        last = labels[-1]
        while last + 1 < end and lines[last + 1].startswith("- "):
            last += 1
        new = entries
    else:
        last = max(at for at in range(start, end) if lines[at].strip())
        # Inside a comment the parser would never read them.
        if _live([*lines[: last + 1], label])[-1] != label:
            raise Conflict(OPEN_COMMENT.format(heading=heading))
        new = ["", label, *entries]
    ending = _ending(text)
    if not lines[last].endswith("\n"):
        lines[last] += ending
    return "".join([*lines[: last + 1], *(line + ending for line in new), *lines[last + 1 :]])


def add_lines(text: str, heading: str, query: str | None, picks: list[Pick]) -> Added:
    """What the section already holds is not added again."""
    _section(_live(text.splitlines(keepends=True)), heading)
    held = parse(text).sections[heading]
    words = " ".join((query or "").split())
    queries = [f"- {words}"] if words and words not in held.queries else []
    known = {(pick.citekey, pick.span) for pick in held.picks}
    fresh = {(pick.citekey, pick.span): pick_line(pick) for pick in picks}
    lines = [line for key, line in fresh.items() if key not in known]
    text = _inserted(text, heading, "queries:", queries)
    return Added(_inserted(text, heading, "picks:", lines), queries, lines)


def with_heading(text: str, heading: str) -> str:
    """`text` with an empty section at its end, unless it has that heading."""
    if heading in parse(text).sections:
        return text
    lines = text.splitlines(keepends=True)
    ending = _ending(text)
    close = ending if lines and not lines[-1].endswith("\n") else ""
    gap = ending if lines and lines[-1].strip() else ""
    return f"{text}{close}{gap}## {heading}{ending}"
