"""`dossier set-card`: recording the reader card a draft is written for, or that it has none."""

import re
from pathlib import Path

from chitragupta.core import results
from chitragupta.core.draft.dossier_files import SCOPE_MD, dossier_dir
from chitragupta.core.draft.scope_md import header_end, hold, with_line, without_line
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Positional
from chitragupta.core.profile.cards import usable
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.wording import ending_of

_LANGUAGE = re.compile(r"(?:^|(?<=\r))- language:", re.MULTILINE)
_LINE_END = re.compile(r"\r\n|\r|\n|\Z")


def _place(text: str, line: str) -> str:
    """Inserts and changes nothing else, so that `without_line` gives back the same bytes."""
    head = text[: header_end(text)]
    if not head.strip():
        return line + ending_of(text) + text
    language = _LANGUAGE.search(head)
    above = _LINE_END.search(text, language.end() if language else len(head.rstrip()))
    if not above.group():
        return text + ending_of(text) + line
    return text[: above.end()] + line + above.group() + text[above.end() :]


def with_card(text: str, name: str) -> str:
    return with_line(text, "card", f"- card: {name}", _place)


def set_card(draft: Path, name: str | None) -> Path:
    """None takes the card off."""
    if name is not None:
        usable(name)
    scope = dossier_dir(draft) / SCOPE_MD
    if not scope.is_file():
        raise NotFound(
            f"No scope.md for {draft}. Run `{prog_for('draft')} dossier init "
            f"{draft} --genre <genre>` first."
        )
    held = hold(scope.parent)
    text = without_line(held.text, "card") if name is None else with_card(held.text, name)
    held.save("The change to scope.md", text)
    return scope


class DossierSetCardPayload(Envelope, results.Noted):
    card: str | None
    scope: str


SET_CARD = Invocation(
    "draft dossier set-card",
    Positional("draft", kind="path"),
    Positional("name"),
    Flag("none", "--none"),
)


@results.command(SET_CARD)
def build_dossier_set_card(
    draft: str, name: str | None = None, *, none: bool = False
) -> DossierSetCardPayload:
    if (name is None) != none:
        raise UsageRefused("Give a card's name or --none, and only one of the two.")
    return DossierSetCardPayload(card=name, scope=str(set_card(Path(draft), name)))
