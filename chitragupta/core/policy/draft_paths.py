"""The bound draft's paths, by the arithmetic of `dossier_dir`, the render
and review mirrors and a figure's sibling rule, pinned to them by a test:
`core/policy/` may not import the config, so the caller fills `Roots`."""

import os
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.policy import scope

FIGURE_SUFFIXES = (".tex", ".txt")

# Every dossier file the core names is decided here, and a test fails on a
# new one. A file tool may write the drafting state the skills keep.
FILE_TOOL_DOSSIER = frozenset(
    {
        "evidence.md",
        "rejected.md",
        "sections.md",
        "steering.md",
        "revisions.md",
        "retrieval.md",
        "paper.md",
        "math.md",
        "style.md",
        "figure-conventions.md",
        # `review feedback` reads it once and deletes it.
        "feedback.json",
    }
)
# `set-language`, which asks every time, and `stamp` write `scope.md`, and
# the skills write it too: a file tool asks in the webapp, where a person
# can answer, and may write it in the terminal.
ASKING_DOSSIER = frozenset({"scope.md"})
# The person's picks, and what a rollback or a carry's Undo trusts: commands
# only. The human may edit `outline.md` in the webapp as in a text editor,
# while the pick route still names a passage and never carries its text. A
# style dismissal is written by `draft style dismiss`, under its policy row;
# a carry record in `carries/` only by `draft carry --apply` and its route.
# `authorship/` is the record of who wrote what: never an agent's own claim.
COMMAND_DOSSIER = frozenset(
    {"outline.md", "versions", "style-dismissed.md", "carries", "authorship"}
)


@dataclass(frozen=True)
class Roots:
    root: Path
    drafts: Path
    dossiers: Path
    rendered: Path
    review: Path


# Each resolved, as a command will open it.
@dataclass(frozen=True)
class DraftPaths:
    draft: Path
    dossier: Path
    figures: Path
    rendered: Path
    review: Path


def real(path: str | os.PathLike) -> Path:
    return Path(os.path.realpath(path))


def of(roots: Roots, draft: str) -> DraftPaths | None:
    """None for a draft that does not resolve under `roots.drafts`."""
    resolved = real(roots.root / draft)
    try:
        below = resolved.relative_to(real(roots.drafts))
    except ValueError:
        return None
    return DraftPaths(
        draft=resolved,
        dossier=real(real(roots.dossiers) / below.parent / below.stem),
        figures=real(resolved.parent / "figures"),
        rendered=real(real(roots.rendered) / below.parent),
        review=real(real(roots.review) / below.parent),
    )


def file_writable(paths: DraftPaths, path: Path, terminal: bool = False) -> bool:
    """Whether a file tool may write `path`, resolved: the draft, one of
    `FILE_TOOL_DOSSIER` in its dossier (and `ASKING_DOSSIER` in the
    terminal), or a figure's `.tex` or `.txt` directly in `figures/`."""
    if path == paths.draft:
        return True
    if path.parent == paths.figures:
        return path.suffix in FIGURE_SUFFIXES
    names = FILE_TOOL_DOSSIER | ASKING_DOSSIER if terminal else FILE_TOOL_DOSSIER
    return path.parent == paths.dossier and path.name in names


def draft_named(roots: Roots, path: Path) -> str | None:
    """`path`, resolved, as a scope file's `draft:` line would name it, or
    None when it is not a draft."""
    try:
        relative = path.relative_to(real(roots.root)).as_posix()
    except ValueError:
        return None
    if scope.draft_problem(relative) or not path.is_relative_to(real(roots.drafts)):
        return None
    return relative


# A dossier below another's `versions/` would let a file tool into what a
# rollback trusts, so one there names no draft.
def _dossier_draft(roots: Roots, path: Path) -> str | None:
    try:
        below = path.parent.relative_to(real(roots.dossiers))
    except ValueError:
        return None
    if not below.parts or COMMAND_DOSSIER & set(below.parts[1:]):
        return None
    return draft_named(roots, real(roots.drafts) / below.parent / f"{below.name}.md")


def terminal_draft(roots: Roots, path: Path) -> str | None:
    """The draft a file write in the terminal scope is judged under: the
    draft `path` is, the draft whose dossier holds it (whether or not the
    draft exists yet), or a draft beside the `figures/` holding it."""
    named = draft_named(roots, path)
    if named is not None:
        return named
    if path.parent.name == "figures":
        return draft_named(roots, path.parent.parent / "sibling.md")
    return _dossier_draft(roots, path)
