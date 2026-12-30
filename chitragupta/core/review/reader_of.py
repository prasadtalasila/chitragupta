"""Whom a draft is read as: the reader on a card, or its own, whom its `scope.md` describes."""

from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier.known_words import reader_text
from chitragupta.core.draft.scope_md import text_of
from chitragupta.core.profile import Card
from chitragupta.core.profile.cards import DRAFT_READER, OWN_TITLE, usable
from chitragupta.core.refusals import UsageRefused


class Read(NamedTuple):
    # What the reader is given to become that reader.
    text: str
    card: Card


def called(name: str) -> str:
    """Inside a sentence."""
    return "this draft's reader" if name == DRAFT_READER else name


def described(draft: Path) -> str:
    """Empty when nothing says who the draft's reader is."""
    return reader_text(text_of(dossier_dir(draft)))


def reader_of(name: str, draft: Path) -> Read:
    if name != DRAFT_READER:
        held, card = usable(name)
        return Read(held.text, card)
    text = described(draft)
    if not text:
        raise UsageRefused(
            f"Nothing says who {draft_relpath(draft)} is written for. Write it under `## Reader` "
            f"in {draft_relpath(dossier_dir(draft))}/scope.md, or name a card with --card."
        )
    given = (
        f"# {OWN_TITLE}\n\n## Reader\n{text}\n\n"
        f"This is what scope.md says, and it lists no terms: judge from it what such a person "
        "knows."
    )
    return Read(given, Card(OWN_TITLE, text, (), (), (), (), (), (), ""))
