"""A pick: a passage a person chose in the webapp, recorded under a section of `outline.md`.

The citekey is the ledger's and the span the core's own passage text, never text the browser sent.
Adding never rewrites: the outline after a pick is the outline before it with lines inserted.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config
from chitragupta.core.journal import read_held, write_unchanged
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier_files import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._outline import Outline, Pick, parse
from chitragupta.core.draft.dossier._outline_add import (
    add_lines,
    pick_line,
    with_heading,
)
from chitragupta.core.draft.dossier._sections import sections
from chitragupta.core.draft.dossier._skeleton import outline_of, skeleton_text
from chitragupta.core.draft.dossier._status_entries import OrphanEntry, PicksEntry
from chitragupta.core.draft.paper_passages import paper_passages, passage_digest
from chitragupta.core.failures import decoded
from chitragupta.core.policy.scope import DRAFT_SUFFIXES, draft_problem
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

CHANGED = "The paper's text changed since it was shown; open it again."
WHOLE_PAGE = "A whole page is not quotable."
NO_OUTLINE = "There is no outline and no draft to build one from."
PREFIX = re.compile(r"^[0-9a-f]{8,64}$")
NOT_A_DIGEST = "The digest is 8 to 64 lowercase hex digits, as `draft paper` prints them."


def no_dossier(draft: Path) -> NotFound:
    return NotFound(f"No dossier for `{draft_relpath(draft)}`. Create one first.")


def chosen(citekey: str, passage: int, digest: str) -> Pick:
    found = paper_passages(citekey)["passages"]
    if not 0 <= passage < len(found):
        raise NotFound(f"{citekey} has no passage {passage}.")
    shown = found[passage]
    if passage_digest(shown["text"]) != digest:
        raise Conflict(CHANGED)
    if not shown["quotable"]:
        raise UsageRefused(WHOLE_PAGE)
    return Pick(citekey, shown["page"], " ".join(shown["text"].split()))


def chosen_by_prefix(citekey: str, passage: int, digest: str) -> Pick:
    """A prefix the passage's own digest does not start with is the changed-paper conflict."""
    if not PREFIX.match(digest):
        raise UsageRefused(NOT_A_DIGEST)
    found = paper_passages(citekey)["passages"]
    full = passage_digest(found[passage]["text"]) if 0 <= passage < len(found) else digest
    return chosen(citekey, passage, full if full.startswith(digest) else digest)


class PickAdded(TypedDict):
    draft: str
    outline: str
    heading: str
    section: int
    added: bool
    skeleton: bool
    entry: str


def _number(outline: Outline, heading: str) -> int:
    return list(outline.sections).index(heading) + 1


def add_pick(draft: Path, heading: str, pick: Pick) -> PickAdded:
    folder = dossier_dir(draft)
    if not folder.is_dir():
        raise no_dossier(draft)
    outline = outline_of(draft)
    held = read_held(outline)
    skeleton = held is None
    if skeleton and not draft.is_file():
        raise Conflict(NO_OUTLINE)
    before = skeleton_text(draft) if held is None else decoded(held, outline)
    text, _, lines = add_lines(with_heading(before, heading), heading, None, [pick])
    if lines or skeleton:
        write_unchanged("The pick", outline, held, text.encode("utf-8"))
    return PickAdded(
        draft=draft_relpath(draft),
        outline=draft_relpath(outline),
        heading=heading,
        section=_number(parse(text), heading),
        added=bool(lines),
        skeleton=skeleton,
        entry=pick_line(pick),
    )


class PickSection(TypedDict):
    number: int
    heading: str
    picks: int
    in_outline: bool
    in_draft: bool


class PickTargets(TypedDict):
    draft: str
    dossier: bool
    outline: str
    outline_exists: bool
    draft_exists: bool
    sections: list[PickSection]


def _draft_titles(draft: Path) -> list[str]:
    if not draft.is_file():
        return []
    outline = sections(draft.read_text(encoding="utf-8"), latex=is_latex(draft))
    return [section.title for section in outline]


def pick_targets(draft: Path) -> PickTargets:
    """With no outline yet, the sections its skeleton would hold."""
    outline = outline_of(draft)
    exists, titles = outline.is_file(), _draft_titles(draft)
    if exists:
        held = parse(outline.read_text(encoding="utf-8")).sections
    elif draft.is_file():
        held = parse(skeleton_text(draft)).sections
    else:
        held = {}
    return PickTargets(
        draft=draft_relpath(draft),
        dossier=outline.parent.is_dir(),
        outline=draft_relpath(outline),
        outline_exists=exists,
        draft_exists=draft.is_file(),
        sections=[
            PickSection(
                number=number,
                heading=heading,
                picks=len(section.picks),
                in_outline=exists,
                in_draft=heading in titles,
            )
            for number, (heading, section) in enumerate(held.items(), 1)
        ],
    )


def undossiered() -> list[str]:
    root = config.DRAFTS_DIR
    found = sorted(p for p in root.rglob("*") if p.suffix in DRAFT_SUFFIXES and p.is_file())
    named = [(path, draft_relpath(path)) for path in found]
    return [
        name for path, name in named if not draft_problem(name) and not dossier_dir(path).is_dir()
    ]


@dataclass(frozen=True)
class PicksReport:
    outline: Outline
    titles: list[str] | None


def picks_entry(report: PicksReport, known: set[str] | None) -> PicksEntry:
    """`orphaned`: picks under a heading the draft no longer has; `absent`: picked citekeys the
    ledger no longer holds. Neither is ever dropped.
    """
    held = {h: s.picks for h, s in report.outline.sections.items() if s.picks}
    keys = {pick.citekey for picks in held.values() for pick in picks}
    orphaned = [
        OrphanEntry(heading=heading, citekey=pick.citekey, page=pick.page)
        for heading, picks in held.items()
        if report.titles is not None and heading not in report.titles
        for pick in picks
    ]
    return PicksEntry(
        total=sum(len(picks) for picks in held.values()),
        sections=len(held),
        orphaned=orphaned,
        absent=sorted(keys - known) if known is not None else [],
    )
