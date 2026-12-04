"""`dossier init --style-from`: what `init` adds once it has the skeleton (#1181)."""

import re
from pathlib import Path

from chitragupta.core import config, results
from chitragupta.core.draft.dossier import (
    SCOPE_MD,
    STYLE_MD,
    DossierError,
    dossier_dir,
    draft_relpath,
    known_citekeys,
)
from chitragupta.core.draft.dossier._create import init
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier._style import learnt_from, remeasure
from chitragupta.core.draft.style_language import language_of
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional

_STYLE_LINE = re.compile(r"^- style:", re.MULTILINE)
_LANGUAGE_LINE = re.compile(r"^- language:.*$", re.MULTILINE)


def record_style(draft: Path, line: str) -> None:
    scope = dossier_dir(draft) / SCOPE_MD
    text = scope.read_text(encoding="utf-8")
    if _STYLE_LINE.search(text):
        return
    text = _LANGUAGE_LINE.sub(lambda found: f"{found.group(0)}\n{line}", text, count=1)
    scope.write_text(text, encoding="utf-8")


def init_styled(
    draft: Path, genre: str, outline: bool, style_from: str
) -> tuple[list[Path], str, str | None]:
    """The files written, the `scope.md` source text, and the dialect filled
    in (None when one was declared or the papers read both ways)."""
    if genre == "digest":
        raise DossierError(
            "A digest copies the papers' own words and has no prose style to learn, "
            "so --style-from does not apply to it."
        )
    # Every refusal (bad key, unparsed paper, Vale missing) comes from here,
    # before `init` writes anything.
    source, dialect = learnt_from(style_from)
    written = init(draft, genre, outline)
    if not (dossier_dir(draft) / STYLE_MD).exists():
        written.append(remeasure(draft, style_from)[0])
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


INIT = Invocation(
    "draft dossier init",
    Positional("draft", kind="path"),
    Option("genre", "--genre"),
    Flag("outline", "--outline"),
    Option("style_from", "--style-from"),
)


@results.command(INIT)
def build_dossier_init(
    draft: str, genre: str, *, outline: bool = False, style_from: str | None = None
) -> DossierInitPayload:
    path = Path(draft)
    if style_from is None:
        written, style, language_set = init(path, genre, outline), None, None
    else:
        written, style, language_set = init_styled(path, genre, outline, style_from)
    return DossierInitPayload(
        dossier=draft_relpath(dossier_dir(path)),
        created=[written_path.name for written_path in written],
        fingerprinted=known_citekeys() is not None,
        ledger=str(config.LEDGER_PATH),
        style=style,
        language_set=language_set,
    )
