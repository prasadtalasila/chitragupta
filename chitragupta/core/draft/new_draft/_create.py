"""`dossier init --title`: the draft and a prepared dossier, all or nothing."""

import shutil
from contextlib import suppress
from datetime import date
from pathlib import Path

from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.latex_escape import escape_latex
from chitragupta.core.draft.dossier_files import STEERING_MD, STYLE_MD, DossierError, dossier_dir
from chitragupta.core.draft.dossier import set_card
from chitragupta.core.draft.dossier._create import init
from chitragupta.core.draft.dossier._figure_conventions import check_genre, switch_on
from chitragupta.core.draft.new_draft._styled import init_styled
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier.outline_write import NewSection, checked_outline
from chitragupta.core.draft.dossier._stage import set_stage
from chitragupta.core.draft.dossier.scope_fill import NewScope, check_scope, fill_scope
from chitragupta.core.draft.style.learnt import learnt_from, read_doc
from chitragupta.core.draft.style.example_papers import Specs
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


def _claim_draft(draft: Path, text: str) -> None:
    try:
        with open(draft, "x", encoding="utf-8") as handle:
            handle.write(text)
    except FileExistsError as exc:
        raise Conflict(f"{draft} already exists; nothing was changed.") from exc


def _claim_dossier(dossier: Path) -> None:
    dossier.parent.mkdir(parents=True, exist_ok=True)
    try:
        dossier.mkdir()
    except FileExistsError as exc:
        raise Conflict(f"{dossier} already exists; nothing was changed.") from exc


def _claim(draft: Path, text: str, dossier: Path, claimed: list[Path]) -> None:
    draft.parent.mkdir(parents=True, exist_ok=True)
    _claim_draft(draft, text)
    claimed.append(draft)
    _claim_dossier(dossier)
    claimed.append(dossier)


def _undo(claimed: list[Path], made: list[Path]) -> None:
    for path in claimed:
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)
    for folder in made:
        with suppress(OSError):
            folder.rmdir()


def _validated(
    draft: Path,
    title: str,
    style_from: Specs | None,
    style_like: str | None,
    scope: NewScope,
    sections: list[NewSection],
) -> tuple[str, Specs | None, str | None, tuple[str, str | None] | None]:
    title = " ".join(title.split())
    if not title:
        raise UsageRefused("--title needs a non-empty title.")
    if style_from is not None and style_like is not None:
        raise UsageRefused("--style-from and --style-like name the same thing; give one.")
    for path in (draft, dossier_dir(draft)):
        if path.exists():
            raise Conflict(f"{path} already exists; nothing was changed.")
    check_scope(scope)
    spec = style_from if style_like is None else style_spec_of(style_like)
    learnt = learnt_from(spec) if spec is not None else None
    return title, spec, checked_outline(sections) if sections else None, learnt


def _record_choices(draft: Path, scope: NewScope) -> str | None:
    """Returns the language given, if any."""
    if scope.get("card", "").strip():
        set_card(draft, scope["card"])
    if not scope.get("language", "").strip():
        return None
    set_language(draft, scope["language"])
    return scope["language"]


def _note_topic(dossier: Path, topic: str) -> None:
    steering = dossier / STEERING_MD
    entry = f"- Topic: {' '.join(topic.split())} ({date.today().isoformat()})\n"
    steering.write_text(steering.read_text(encoding="utf-8") + entry, encoding="utf-8")


def _note_intent(dossier: Path, topic: str, skeleton: bool) -> None:
    if topic.strip():
        _note_topic(dossier, topic)
    if skeleton:
        set_stage(dossier, "skeleton-planned")


def _write_skeleton(
    draft: Path,
    genre: str,
    outline: bool,
    spec: Specs | None,
    learnt: tuple[str, str | None] | None,
) -> tuple[list[Path], str | None, str | None]:
    if spec is None:
        return init(draft, genre, outline), None, None
    return init_styled(draft, genre, outline, spec, learnt)


def create(
    draft: Path,
    genre: str,
    title: str,
    *,
    outline: bool = False,
    style_from: Specs | None = None,
    style_like: str | None = None,
    figure_conventions: bool = False,
    topic: str = "",
    scope: NewScope | None = None,
    sections: list[NewSection] | None = None,
    skeleton: bool = False,
) -> tuple[list[Path], str | None, str | None]:
    """Returns the files written, the style source text and the dialect filled in."""
    scope = scope or NewScope()
    dossier = dossier_dir(draft)
    if figure_conventions:
        check_genre(draft, genre)
    title, spec, outline_body, learnt = _validated(
        draft, title, style_from, style_like, scope, sections or []
    )
    made = [*_missing_dirs(draft.parent), *_missing_dirs(dossier.parent)]
    claimed: list[Path] = []
    try:
        _claim(draft, _title_line(draft, title), dossier, claimed)
        written, source, dialect = _write_skeleton(
            draft, genre, outline or outline_body is not None, spec, learnt
        )
        written.insert(0, draft)
        fill_scope(draft, scope)
        if outline_body is not None:
            (dossier / "outline.md").write_text(outline_body, encoding="utf-8")
        dialect = _record_choices(draft, scope) or dialect
        if figure_conventions:
            written.extend(switch_on(draft, genre))
        _note_intent(dossier, topic, skeleton)
    except BaseException:
        _undo(claimed, made)
        raise
    return written, source, dialect
