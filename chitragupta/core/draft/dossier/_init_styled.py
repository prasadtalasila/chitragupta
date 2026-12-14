"""`dossier init --style-from`: learn the style, write the skeleton, record it (#1181)."""

from pathlib import Path

from chitragupta.core.draft.dossier import STYLE_MD, DossierError, dossier_dir
from chitragupta.core.draft.dossier._create import init
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier._style import learnt_from, read_doc, remeasure
from chitragupta.core.draft.dossier._style_scope import record_style, source_line
from chitragupta.core.draft.style_language import language_of


def init_styled(
    draft: Path,
    genre: str,
    outline: bool,
    style_from: str,
    learnt: tuple[str, str | None] | None = None,
) -> tuple[list[Path], str, str | None]:
    """The files written, the `scope.md` source text (a kept `style.md`'s
    own, so `scope.md` never names papers the file does not hold), and the
    dialect filled in (None when one was declared or the papers read both
    ways)."""
    if genre == "digest":
        raise DossierError(
            "A digest copies the papers' own words and has no prose style to learn, "
            "so --style-from does not apply to it."
        )
    # Every refusal (bad key, unparsed paper, Vale missing) comes from here,
    # before `init` writes anything.
    source, dialect = learnt_from(style_from) if learnt is None else learnt
    target = dossier_dir(draft) / STYLE_MD
    kept = source_line(read_doc(target)[1]) if target.exists() else None
    written = init(draft, genre, outline)
    if kept is None:
        written.append(remeasure(draft, style_from)[0])
    source = kept or source
    record_style(draft, f"- style: {source}")
    language_set = None
    if dialect is not None and language_of(draft) is None:
        set_language(draft, dialect)
        language_set = dialect
    return written, source, language_set
