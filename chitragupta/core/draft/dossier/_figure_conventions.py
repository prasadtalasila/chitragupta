"""`dossier init --figure-conventions`: the per-draft opt-in to figure conventions learnt from
source figures. The file's existence is the switch; the skill writes its blocks.
"""

import re
from pathlib import Path

from chitragupta.core._journal_steps import refuse_in_flight, write_draft_file
from chitragupta.core.draft.dossier import (
    FIGURE_CONVENTIONS_MD,
    SCOPE_MD,
    DossierError,
    dossier_dir,
    recorded_genre,
)
from chitragupta.core.draft.dossier._language import header_end, read_scope, write_scope

GENRES = ("survey", "thesis-chapter", "textbook-chapter")

_LINE = "- figure-conventions: on"
_LINE_PATTERN = re.compile(r"^- figure-conventions:.*$", re.MULTILINE)
_BULLETS = re.compile(r"\A#[^\n]*\n\n(?:- [^\n]*\n(?:[ \t]+\S[^\n]*\n)*)+")

_SKELETON = """# Figure conventions

<!-- One block per section that gets a figure, written by a model that
     can read images, from the source figures the section's kept
     evidence names. The procedure and the block's fields:
     .claude/skills/figure-drawer/references/conventions.md -->
"""


def is_on(dossier: Path) -> bool:
    return (dossier / FIGURE_CONVENTIONS_MD).is_file()


def check_genre(draft: Path, genre: str) -> None:
    """Before anything is written; a recorded genre wins over the argument."""
    recorded = recorded_genre(dossier_dir(draft))
    if (recorded or genre) not in GENRES:
        raise DossierError(
            f"figure conventions are for survey, thesis-chapter and textbook-chapter "
            f"drafts; this one is {recorded or genre}. Nothing was changed."
        )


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
    text, ending, held = read_scope(scope)
    end = header_end(text)
    if _LINE_PATTERN.search(text[:end]):
        text = _LINE_PATTERN.sub(lambda _: _LINE, text[:end], count=1) + text[end:]
    else:
        bullets = _BULLETS.search(text)
        end = bullets.end() if bullets else len(text)
        lead = "" if text[:end].endswith("\n") else "\n"
        text = f"{text[:end]}{lead}{_LINE}\n{text[end:]}"
    write_scope(scope, text, ending, held)
    return created
