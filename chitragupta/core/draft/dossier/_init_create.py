"""`dossier init --title`: the draft and a prepared dossier, all or nothing (#1469)."""

import shutil
from contextlib import suppress
from datetime import date
from pathlib import Path

from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.latex_escape import escape_latex
from chitragupta.core.draft.dossier import (
    STEERING_MD,
    STYLE_MD,
    DossierError,
    dossier_dir,
)
from chitragupta.core.draft.dossier._create import init
from chitragupta.core.draft.dossier._figure_conventions import check_genre, switch_on
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier._outline_write import NewSection, checked_outline
from chitragupta.core.draft.dossier._scope_fill import NewScope, check_scope, fill_scope
from chitragupta.core.draft.dossier._style import learnt_from, read_doc
from chitragupta.core.refusals import Conflict, UsageRefused

__all__ = ["NewScope", "NewSection", "create", "style_spec_of"]


def style_spec_of(other_draft: str) -> str:
    target = dossier_dir(Path(other_draft)) / STYLE_MD
    if not target.is_file():
        raise DossierError(
            f"{other_draft} has no style.md to copy: its dossier never learnt a style."
        )
    return ", ".join(read_doc(target)[1].papers)


def _title_line(draft: Path, title: str) -> str:
    if is_latex(draft):
        return f"\\section{{{escape_latex(title)}}}\n"
    return f"# {title}\n"


def _missing_dirs(path: Path) -> list[Path]:
    missing = []
    while not path.exists():
        missing.append(path)
        path = path.parent
    return missing


def _undo(draft: Path, dossier: Path, made: list[Path]) -> None:
    draft.unlink(missing_ok=True)
    shutil.rmtree(dossier, ignore_errors=True)
    for folder in made:
        with suppress(OSError):
            folder.rmdir()


def create(
    draft: Path,
    genre: str,
    title: str,
    *,
    outline: bool = False,
    style_from: str | None = None,
    style_like: str | None = None,
    figure_conventions: bool = False,
    topic: str = "",
    scope: NewScope | None = None,
    sections: list[NewSection] | None = None,
) -> tuple[list[Path], str | None, str | None]:
    """The files written, the style source text and the dialect filled in."""
    title = " ".join(title.split())
    if not title:
        raise UsageRefused("--title needs a non-empty title.")
    if style_from is not None and style_like is not None:
        raise UsageRefused("--style-from and --style-like name the same thing; give one.")
    sections = sections or []
    scope = scope or NewScope()
    dossier = dossier_dir(draft)
    for path in (draft, dossier):
        if path.exists():
            raise Conflict(f"{path} already exists; nothing was changed.")
    check_scope(scope)
    if figure_conventions:
        check_genre(draft, genre)
    spec = style_from if style_like is None else style_spec_of(style_like)
    if spec is not None:
        learnt_from(spec)
    outline_body = checked_outline(sections) if sections else None
    made = [*_missing_dirs(draft.parent), *_missing_dirs(dossier.parent)]
    try:
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(_title_line(draft, title), encoding="utf-8")
        outline = outline or outline_body is not None
        if spec is None:
            written, source, dialect = init(draft, genre, outline), None, None
        else:
            # Deferred: _init_style imports this module.
            # pylint: disable-next=import-outside-toplevel
            from chitragupta.core.draft.dossier._init_style import init_styled

            written, source, dialect = init_styled(draft, genre, outline, spec)
        written.insert(0, draft)
        fill_scope(draft, scope)
        if outline_body is not None:
            (dossier / "outline.md").write_text(outline_body, encoding="utf-8")
        if "language" in scope:
            set_language(draft, scope["language"])
            dialect = scope["language"]
        if figure_conventions:
            written.extend(switch_on(draft, genre))
        if topic.strip():
            steering = dossier / STEERING_MD
            entry = f"- Topic: {' '.join(topic.split())} ({date.today().isoformat()})\n"
            steering.write_text(steering.read_text(encoding="utf-8") + entry, encoding="utf-8")
    except BaseException:
        _undo(draft, dossier, made)
        raise
    return written, source, dialect
