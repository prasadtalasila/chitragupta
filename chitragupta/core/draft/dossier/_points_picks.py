"""Which pick of `outline.md` an `**Unused pick:**` line names, so the two can be dropped together.

The line holds the citekey, the page and a few of the words, so two picks may fit it. None is named
then: dropping the wrong one would lose evidence the author chose.
"""

import re
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple, TypedDict

from chitragupta.core.draft.dossier_files import OUTLINE_MD
from chitragupta.core.draft.dossier._outline import Pick, parse as parse_outline, span_digest
from chitragupta.core.draft.dossier._points import Entry, Parsed

_PAGE = re.compile(r"\bpp?\.\s*(\d+|\?)")
_EDGES = " ()\t`'\"“”‘’.…:;,-–"


class UnusedPick(TypedDict):
    """`line` is the entry's. `heading` and `digest` are what `dossier drop-pick` names the pick by,
    and None when no pick of the outline, or more than one, fits the line.
    """

    line: int
    citekey: str | None
    page: int | None
    words: str
    heading: str | None
    digest: str | None


class _Held(NamedTuple):
    heading: str
    pick: Pick


def _names(citekey: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![\w:-]){re.escape(citekey)}(?![\w:-])")


def _words(text: str, citekey: str) -> tuple[int | None, str]:
    left = _names(citekey).sub("", text)
    page = _PAGE.search(left)
    left = _PAGE.sub("", left, count=1)
    number = int(page.group(1)) if page and page.group(1) != "?" else None
    return number, left.strip(_EDGES)


def _fitting(entry: Entry, held: list[_Held]) -> list[_Held]:
    found = [
        one
        for one in held
        if _names(one.pick.citekey).search(entry.text)
        and _words(entry.text, one.pick.citekey)[1].casefold()
        in " ".join(one.pick.span.split()).casefold()
    ]
    page = _words(entry.text, found[0].pick.citekey)[0] if found else None
    nearer: tuple[Callable[[_Held], bool], ...] = (
        lambda one: one.heading == entry.section,
        lambda one: one.pick.page == page,
    )
    for near in nearer:
        found = [one for one in found if near(one)] or found
    return found


def _unused(entry: Entry, held: list[_Held]) -> UnusedPick:
    fitting = _fitting(entry, held)
    if len(fitting) == 1:
        heading, pick = fitting[0]
        return UnusedPick(
            line=entry.line,
            citekey=pick.citekey,
            page=pick.page,
            words=pick.span,
            heading=heading,
            digest=span_digest(pick.span),
        )
    keys = {one.pick.citekey for one in held if _names(one.pick.citekey).search(entry.text)}
    citekey = keys.pop() if len(keys) == 1 else None
    page, words = _words(entry.text, citekey) if citekey else (None, entry.text)
    return UnusedPick(
        line=entry.line, citekey=citekey, page=page, words=words, heading=None, digest=None
    )


def unused_picks(dossier: Path, parsed: Parsed) -> list[UnusedPick]:
    entries = [entry for entry in parsed.entries if entry.kind == "unused_pick"]
    path = dossier / OUTLINE_MD
    if not entries:
        return []
    outline = parse_outline(path.read_text(encoding="utf-8")).sections if path.is_file() else {}
    held = [_Held(head, pick) for head, section in outline.items() for pick in section.picks]
    return [_unused(entry, held) for entry in entries]
