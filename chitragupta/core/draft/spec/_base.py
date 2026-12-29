"""Where a book's spec and its sign-off are, and what a sign-off is measured against. It imports no
other module of this package.
"""

import re
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.markup._prose_lines import _prose_lines
from chitragupta.core.refusals import OutsideProject
from chitragupta.core.text_digest import digest

SPEC_MD = "spec.md"
SIGNOFF_MD = "signoff.md"

# The id is optional in the *regex* and required by `_unit_problem`, so a heading missing its id is
# reported by name.
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*(?:\{#([^}\s]+)\})?\s*$")


class SpecError(OutsideProject):
    pass


def spec_dir(book: Path) -> Path:
    """The book's whole relative path is mirrored. Raises for a book outside `content/drafts/`: an
    unmirrored artefact is found by nothing later.
    """
    try:
        relative = Path(book).resolve().relative_to(config.DRAFTS_DIR.resolve())
    except ValueError as exc:
        raise SpecError(
            f"{book} is not under {config.DRAFTS_DIR}. A spec mirrors its book's "
            "path, so the book has to live where the genre skills save a draft."
        ) from exc
    target = config.SPECS_DIR / relative
    # Both sides are resolved; this catches a content/specs/ directory symlinked out of the tree.
    if not config.resolves_inside(target, config.SPECS_DIR):
        raise SpecError(
            f"{target} resolves to {target.resolve()}, outside "
            f"{config.SPECS_DIR.resolve()}. Remove the symlink, or point "
            "[content].dir (config.toml) at the tree you are really working in."
        )
    return target


def spec_path(book: Path) -> Path:
    return spec_dir(book) / SPEC_MD


def signoff_path(book: Path) -> Path:
    return spec_dir(book) / SIGNOFF_MD


def chapter_digests(text: str) -> dict[str, str]:
    """Keyed by id, so rewording cannot orphan an approval. Headings are found via `_prose_lines`,
    but spans are digested from **raw** lines, fences included: a fenced example is part of what a
    person approves.
    """
    lines = text.splitlines()
    # (line index, chapter id or None). `None` closes a span without opening one.
    boundaries: list[tuple[int, str | None]] = []
    for number, line in _prose_lines(lines):
        match = _HEADING.match(line)
        if match and len(match.group(1)) <= 3:
            chapter = match.group(3) if len(match.group(1)) == 3 else None
            boundaries.append((number - 1, chapter))

    digests: dict[str, str] = {}
    for position, (start, chapter) in enumerate(boundaries):
        if chapter is None:
            continue
        following = boundaries[position + 1 :]
        end = following[0][0] if following else len(lines)
        digests[chapter] = digest("\n".join(lines[start:end]))
    return digests
