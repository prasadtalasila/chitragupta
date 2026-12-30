"""`dossier init --style-from`: what `init` adds once it has the skeleton (#1181)."""

from pathlib import Path

from chitragupta.core import config, results
from chitragupta.core.draft.dossier_files import (
    dossier_dir,
    draft_relpath,
    known_citekeys,
)
from chitragupta.core.draft.scope_md import require_own_dossier
from chitragupta.core.draft.dossier._runs import mark_run
from chitragupta.core.draft.dossier.session import run_session
from chitragupta.core.draft.dossier._create import init
from chitragupta.core.draft.dossier._figure_conventions import check_genre, switch_on
from chitragupta.core.draft.dossier._init_prepare import load as load_prepare
from chitragupta.core.draft.dossier._init_styled import init_styled
from chitragupta.core.draft.dossier._init_create import NewScope, NewSection, create
from chitragupta.core.draft.dossier._style_sources import Specs
from chitragupta.core.draft.dossier._stage import (
    Stage,
    check_plannable,
    set_stage,
    stage_of,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused


class DossierInitPayload(Envelope, results.Noted):
    dossier: str
    created: list[str]
    fingerprinted: bool
    ledger: str
    style: str | None
    language_set: str | None
    draft_created: str | None
    figure_conventions: bool
    stage: Stage | None


INIT = Invocation(
    "draft dossier init",
    Positional("draft", kind="path"),
    Option("genre", "--genre"),
    Flag("outline", "--outline"),
    Option("style_from", "--style-from", kind="append"),
    Flag("figure_conventions", "--figure-conventions"),
    Option("style_like", "--style-like"),
    Option("title", "--title"),
    Option("topic", "--topic", default=""),
    Option("prepare", "--prepare"),
    Flag("skeleton", "--skeleton"),
)


@results.command(INIT)
def build_dossier_init(
    draft: str,
    genre: str,
    *,
    outline: bool = False,
    style_from: Specs | None = None,
    figure_conventions: bool = False,
    title: str | None = None,
    topic: str = "",
    scope: NewScope | None = None,
    sections: list[NewSection] | None = None,
    style_like: str | None = None,
    prepare: str | None = None,
    skeleton: bool = False,
) -> DossierInitPayload:
    path = Path(draft)
    require_own_dossier(path)
    if skeleton:
        check_plannable(path, genre)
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
        if skeleton:
            set_stage(dossier_dir(path), "skeleton-planned")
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
            skeleton=skeleton,
        )
    mark_run(path, "start", None, run_session())
    return DossierInitPayload(
        dossier=draft_relpath(dossier_dir(path)),
        created=[written_path.name for written_path in written],
        fingerprinted=known_citekeys() is not None,
        ledger=str(config.LEDGER_PATH),
        style=style,
        language_set=language_set,
        draft_created=draft if title is not None else None,
        figure_conventions=figure_conventions,
        stage=stage_of(dossier_dir(path)),
    )
