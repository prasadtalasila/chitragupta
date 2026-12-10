"""`dossier init --figure-conventions`: the per-draft opt-in to figure
conventions learnt from the source figures its kept passages reference.

The file's existence is the switch, as `style.md`'s is for a learnt
style; the skill writes its blocks.
"""

import re
from pathlib import Path

from chitragupta.core.draft.dossier import (
    FIGURE_CONVENTIONS_MD,
    SCOPE_MD,
    DossierError,
    dossier_dir,
    recorded_genre,
)

GENRES = ("survey", "thesis-chapter", "textbook-chapter")

_LINE = "- figure-conventions: on"
_LINE_PATTERN = re.compile(r"^- figure-conventions:.*$", re.MULTILINE)
_BULLETS = re.compile(r"\A#[^\n]*\n\n(?:- [^\n]*\n)+")

_SKELETON = """# Figure conventions

<!-- One block per section that gets a figure, written by a model that
     can read images, from the source figures the section's kept
     evidence names. The procedure and the block's fields:
     .claude/skills/figure-drawer/references/conventions.md -->
"""


def is_on(dossier: Path) -> bool:
    return (dossier / FIGURE_CONVENTIONS_MD).is_file()


def check_genre(draft: Path, genre: str) -> None:
    """Refuses, before anything is written, a genre that draws no figure
    from source conventions; a recorded genre wins over the argument."""
    recorded = recorded_genre(dossier_dir(draft))
    if (recorded or genre) not in GENRES:
        raise DossierError(
            f"figure conventions are for survey, thesis-chapter and textbook-chapter "
            f"drafts; this one is {recorded or genre}. Nothing was changed."
        )


def switch_on(draft: Path, genre: str) -> list[Path]:
    """Write the skeleton unless present, and set `scope.md`'s line.
    Returns what it created."""
    check_genre(draft, genre)
    target = dossier_dir(draft)
    created = []
    path = target / FIGURE_CONVENTIONS_MD
    if not path.exists():
        path.write_text(_SKELETON, encoding="utf-8")
        created.append(path)
    scope = target / SCOPE_MD
    text = scope.read_text(encoding="utf-8")
    if _LINE_PATTERN.search(text):
        text = _LINE_PATTERN.sub(lambda _: _LINE, text, count=1)
    else:
        bullets = _BULLETS.search(text)
        end = bullets.end() if bullets else len(text)
        lead = "" if text[:end].endswith("\n") else "\n"
        text = f"{text[:end]}{lead}{_LINE}\n{text[end:]}"
    scope.write_text(text, encoding="utf-8")
    return created
