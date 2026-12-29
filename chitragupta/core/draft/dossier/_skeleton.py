"""`dossier skeleton`: a skeleton `outline.md` built from a draft's own headings. A person's
command, never an agent's: the outline holds the person's picks, and an existing one is never
regenerated.
"""

from pathlib import Path
from typing import TypedDict

from chitragupta.core.progname import prog_for
from chitragupta.core import results
from chitragupta.core.journal import write_draft_file
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier_files import OUTLINE_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._sections import Section, sections
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.draft.references_section import section_start
from chitragupta.core.refusals import Conflict, NotFound

MAX_LEVEL = 6
EXISTS = "`{outline}` exists and is never regenerated; add a heading to it by hand."


def _kept(text: str, found: list[Section]) -> list[Section]:
    start = section_start(text.splitlines(keepends=True))
    return [section for section in found if start is None or section.start != start + 1]


def titled(text: str, *, latex: bool = False) -> tuple[Section | None, list[Section]]:
    """A draft's title, its first level-1 heading, and every other heading but the References."""
    found = _kept(text, sections(text, latex=latex))
    title = next((section for section in found if section.level == 1), None)
    return title, [section for section in found if section is not title]


def skeleton_text(draft: Path) -> str:
    """The draft's first level-1 heading, or its file name's stem, is the title; each other heading
    goes at `##` and below, capped at six. The References heading is left out.
    """
    title, rest = titled(draft.read_text(encoding="utf-8"), latex=is_latex(draft))
    top = min((section.level for section in rest), default=2)
    lines = [f"# {title.title if title else draft.stem}", ""]
    for section in rest:
        lines += [f"{'#' * min(MAX_LEVEL, 2 + section.level - top)} {section.title}", ""]
    return "\n".join(lines)


def outline_of(draft: Path) -> Path:
    return dossier_dir(draft) / OUTLINE_MD


def write_skeleton(draft: Path) -> Path:
    """Refuses a missing draft or dossier, and an outline that already exists."""
    if not draft.is_file():
        raise NotFound(f"No such draft: {draft_relpath(draft)}")
    outline = outline_of(draft)
    if not outline.parent.is_dir():
        raise NotFound(
            f"No dossier for `{draft_relpath(draft)}`. Create one with "
            f"`{prog_for('draft')} dossier init {draft_relpath(draft)} --genre <genre>`."
        )
    if outline.exists():
        raise Conflict(EXISTS.format(outline=draft_relpath(outline)))
    write_draft_file("The outline", outline, skeleton_text(draft))
    return outline


class SkeletonSection(TypedDict):
    heading: str
    level: int


class DossierSkeletonPayload(Envelope, results.Noted):
    draft: str
    outline: str
    title: str
    sections: list[SkeletonSection]


SKELETON = Invocation("draft dossier skeleton", Positional("draft", kind="path"))


@results.command(SKELETON)
def build_dossier_skeleton(draft: str) -> DossierSkeletonPayload:
    outline = write_skeleton(Path(draft))
    lines = outline.read_text(encoding="utf-8").splitlines()
    headings = [line.split(" ", 1) for line in lines if line.startswith("#")]
    return DossierSkeletonPayload(
        draft=draft_relpath(Path(draft)),
        outline=draft_relpath(outline),
        title=headings[0][1],
        sections=[SkeletonSection(heading=h, level=len(m)) for m, h in headings[1:]],
    )
