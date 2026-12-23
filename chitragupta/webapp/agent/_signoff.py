"""A sign-off card's text, with the digest of what it records read afresh."""

from pathlib import Path

from chitragupta.core.draft import spec, unit
from chitragupta.core.policy import cards
from chitragupta.core.refusals import Refusal

UNREADABLE = "unreadable"


def _digest(subject: cards.SignOff, root: Path) -> str:
    book = root / subject.book
    try:
        if subject.unit is None:
            path = spec.spec_path(book)
        else:
            path = unit.draft_path(book, subject.unit)
        return spec.digest(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, Refusal):
        return UNREADABLE


def subject_card(subject: cards.SignOff, root: Path) -> str:
    """The agent's sign-off card and the webapp's confirmation must say this, word for word."""
    return cards.sign_off_card(subject, _digest(subject, root))


def card(line: str, root: Path) -> str:
    subject = cards.sign_off_subject(line)
    return cards.sign_off_card(None, "") if subject is None else subject_card(subject, root)
