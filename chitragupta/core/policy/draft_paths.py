"""The bound draft's paths, by the arithmetic of `dossier_dir`, the render
and review mirrors and a figure's sibling rule, pinned to them by a test:
`core/policy/` may not import the config, so the caller fills `Roots`."""

import os
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.policy import scope

FIGURE_SUFFIXES = (".tex", ".txt")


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


def file_writable(paths: DraftPaths, path: Path) -> bool:
    """Whether a file tool may write `path`, resolved: the draft, a dossier
    file other than `outline.md` and `versions/`, which only commands write,
    or a figure's `.tex` or `.txt` directly in `figures/`."""
    if path == paths.draft:
        return True
    if path.parent == paths.figures:
        return path.suffix in FIGURE_SUFFIXES
    if path == paths.dossier or not path.is_relative_to(paths.dossier):
        return False
    below = path.relative_to(paths.dossier).as_posix().casefold()
    return below != "outline.md" and below.split("/")[0] != "versions"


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
