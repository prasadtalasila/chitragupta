"""`dossier init --style-from`: what `init` adds once it has the skeleton (#1181)."""

from pathlib import Path

from chitragupta.core import config, results
from chitragupta.core.draft.dossier import (
    STYLE_MD,
    DossierError,
    dossier_dir,
    draft_relpath,
    known_citekeys,
)
from chitragupta.core.draft.dossier._create import init
from chitragupta.core.draft.dossier._figure_conventions import check_genre, switch_on
from chitragupta.core.draft.dossier._init_prepare import load as load_prepare
from chitragupta.core.draft.dossier._init_create import NewScope, NewSection, create
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier._style import learnt_from, read_doc, remeasure
from chitragupta.core.draft.dossier._style_scope import record_style, source_line
from chitragupta.core.draft.style_language import language_of
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused


def init_styled(
    draft: Path, genre: str, outline: bool, style_from: str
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
    source, dialect = learnt_from(style_from)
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


class DossierInitPayload(Envelope, results.Noted):
    dossier: str
    created: list[str]
    fingerprinted: bool
    ledger: str
    style: str | None
    language_set: str | None
    draft_created: str | None
    figure_conventions: bool


INIT = Invocation(
    "draft dossier init",
    Positional("draft", kind="path"),
    Option("genre", "--genre"),
    Flag("outline", "--outline"),
    Option("style_from", "--style-from"),
    Flag("figure_conventions", "--figure-conventions"),
    Option("style_like", "--style-like"),
    Option("title", "--title"),
    Option("topic", "--topic", default=""),
    Option("prepare", "--prepare"),
)


@results.command(INIT)
def build_dossier_init(
    draft: str,
    genre: str,
    *,
    outline: bool = False,
    style_from: str | None = None,
    figure_conventions: bool = False,
    title: str | None = None,
    topic: str = "",
    scope: NewScope | None = None,
    sections: list[NewSection] | None = None,
    style_like: str | None = None,
    prepare: str | None = None,
) -> DossierInitPayload:
    path = Path(draft)
    if title is None:
        if topic or scope or sections or style_like or prepare:
            raise UsageRefused("--topic, --prepare and --style-like need --title.")
        if figure_conventions:
            check_genre(path, genre)
        if style_from is None:
            written, style, language_set = init(path, genre, outline), None, None
        else:
            written, style, language_set = init_styled(path, genre, outline, style_from)
        if figure_conventions:
            written = [*written, *switch_on(path, genre)]
    else:
        if prepare is not None:
            scope, sections = load_prepare(prepare)
        written, style, language_set = create(
            path,
            genre,
            title,
            outline=outline,
            style_from=style_from,
            style_like=style_like,
            figure_conventions=figure_conventions,
            topic=topic,
            scope=scope,
            sections=sections,
        )
    return DossierInitPayload(
        dossier=draft_relpath(dossier_dir(path)),
        created=[written_path.name for written_path in written],
        fingerprinted=known_citekeys() is not None,
        ledger=str(config.LEDGER_PATH),
        style=style,
        language_set=language_set,
        draft_created=draft if title is not None else None,
        figure_conventions=figure_conventions,
    )
