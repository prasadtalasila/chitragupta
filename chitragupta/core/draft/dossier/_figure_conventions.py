"""`dossier init --figure-conventions`: the per-draft opt-in to figure conventions learnt from
source figures. The file's existence is the switch; the skill writes its blocks.
"""

import re
from pathlib import Path
from typing import TypedDict

from chitragupta.core.journal import refuse_in_flight, write_draft_file
from chitragupta.core.draft.dossier_files import (
    FIGURE_CONVENTIONS_MD,
    SCOPE_MD,
    DossierError,
    dossier_dir,
)
from chitragupta.core.draft.scope_md import hold, recorded_genre, with_line

GENRES = ("survey", "thesis-chapter", "textbook-chapter")

_LINE = "- figure-conventions: on"
_BULLETS = re.compile(r"\A#[^\n]*\n\n(?:- [^\n]*\n(?:[ \t]+\S[^\n]*\n)*)+")

_SKELETON = """# Figure conventions

<!-- One block per section that gets a figure, written by a model that
     can read images, from the source figures the section's kept
     evidence names. The procedure and the block's fields:
     .claude/skills/figure-drawer/references/conventions.md -->
"""


def is_on(dossier: Path) -> bool:
    return (dossier / FIGURE_CONVENTIONS_MD).is_file()


class FigureConventions(TypedDict):
    # The dossier file's name while they are on.
    name: str | None
    # Whether this draft can switch them on.
    offered: bool
    said: str


def conventions_of(draft: Path) -> FigureConventions:
    dossier = dossier_dir(draft)
    if not is_on(dossier):
        offered = recorded_genre(dossier) in GENRES
        said = (
            "This draft does not use them."
            if offered
            else "A survey, a thesis chapter or a textbook chapter can use them."
        )
        return FigureConventions(name=None, offered=offered, said=said)
    text = (dossier / FIGURE_CONVENTIONS_MD).read_text(encoding="utf-8", errors="replace")
    learnt = len(re.findall(r"^## ", text, re.MULTILINE))
    said = "Switched on. The agent has not learnt any yet."
    if learnt:
        said = f"Learnt from the source figures of {learnt} section{'' if learnt == 1 else 's'}."
    return FigureConventions(name=FIGURE_CONVENTIONS_MD, offered=False, said=said)


def check_genre(draft: Path, genre: str) -> None:
    """Before anything is written; a recorded genre wins over the argument."""
    recorded = recorded_genre(dossier_dir(draft))
    if (recorded or genre) not in GENRES:
        raise DossierError(
            f"figure conventions are for survey, thesis-chapter and textbook-chapter "
            f"drafts; this one is {recorded or genre}. Nothing was changed."
        )


def _place(text: str, line: str) -> str:
    bullets = _BULLETS.search(text)
    end = bullets.end() if bullets else len(text)
    lead = "" if text[:end].endswith("\n") else "\n"
    return f"{text[:end]}{lead}{line}\n{text[end:]}"


def switch_on(draft: Path, genre: str) -> list[Path]:
    """Returns what it created."""
    check_genre(draft, genre)
    target = dossier_dir(draft)
    created = []
    path = target / FIGURE_CONVENTIONS_MD
    scope = target / SCOPE_MD
    refuse_in_flight("The change to scope.md", [path, scope])
    if not path.exists():
        write_draft_file("The change to scope.md", path, _SKELETON)
        created.append(path)
    held = hold(target)
    text = with_line(held.lf(), "figure-conventions", _LINE, _place)
    held.save_lf("The change to scope.md", text)
    return created
