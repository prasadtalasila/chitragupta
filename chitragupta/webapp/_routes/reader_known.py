"""A person's word on who a draft's reader is and what they know, kept in its `scope.md`."""

from pathlib import Path
from typing import Annotated, Any

from pydantic import AfterValidator

from chitragupta.core.draft.dossier import build_dossier_set_card
from chitragupta.core.profile.cards import DRAFT_READER, labels, usable
from chitragupta.core.review import report_path
from chitragupta.core.review.reader_of import called
from chitragupta.core.review.reader.marking import build_reader_known, chapter_title
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation, dossier_files
from chitragupta.webapp._routes._reads import CardName, ReaderName, Text
from chitragupta.webapp._routes.draft_authored import OnDraft, draft_of, the_draft, watched
from chitragupta.webapp._routes.profile_cards import card_files, written_text

MAX_WORD = 2000
Word = Annotated[str, AfterValidator(written_text(MAX_WORD, 1))]


class Knows(OnDraft):
    card: ReaderName
    # A finding's id.
    knows: Text


class Forgets(OnDraft):
    card: ReaderName
    # A word, or a finding's id.
    forgets: Word


class SetCard(OnDraft):
    # Null takes the card off.
    card: CardName | None


def _said(arguments: dict[str, Any], says: str) -> str:
    draft, card = arguments["draft"], arguments["card"]
    title = chapter_title(Path(draft))
    where = f"{title} (`{draft}`) and in the chapters after it" if title else f"`{draft}`"
    reader = called(card) if card == DRAFT_READER else labels().get(card, card)
    return says.format(where=where, reader=reader)


def _knows_said(arguments: dict[str, Any]) -> Confirmation:
    says = "The finding's term then counts as known to {reader} in {where}. No card is changed."
    return Confirmation("Mark the term as known?", _said(arguments, says))


def _forgets_said(arguments: dict[str, Any]) -> Confirmation:
    word = arguments["forgets"].replace("{", "{{").replace("}", "}}")
    says = f"`{word}` then no longer counts as known to {{reader}} in {{where}}."
    return Confirmation("Take the word off?", _said(arguments, says))


def _watch(arguments: dict[str, Any]) -> list[Path]:
    draft = arguments["draft"]
    report = report_path(Path(draft), "reader", "json")
    return [*dossier_files(draft), report, *card_files(arguments)]


def _card_said(arguments: dict[str, Any]) -> Confirmation:
    draft, card = arguments["draft"], arguments["card"]
    if card is None:
        text = (
            f"This takes the card's line out of `{draft}`'s scope.md. The agent then writes the "
            "draft without a card. The words marked as known stay."
        )
        return Confirmation("Take the reader card off?", text, action="Take it off")
    # Refused before the dialog can write, as the core would refuse it after.
    usable(card)
    return Confirmation(
        "Set the reader card?",
        f"This records {labels().get(card, card)} as the reader of `{draft}` in its scope.md. The "
        "agent then uses the terms this reader knows and explains the others. The text written "
        "so far does not change.",
    )


def _card_watch(arguments: dict[str, Any]) -> list[Path]:
    return watched(arguments) + (card_files(arguments) if arguments["card"] else [])


ROUTES = (
    AuthoredRoute(
        "/api/draft/dossier/set-card",
        177,
        SetCard,
        build_dossier_set_card,
        lambda b: {"draft": draft_of(b), "card": b.card, "none": b.card is None},
        _card_said,
        _card_watch,
        writes=the_draft,
        label="Set the card",
    ),
    AuthoredRoute(
        "/api/review/reader/knows",
        176,
        Knows,
        build_reader_known,
        lambda body: {"draft": draft_of(body), "card": body.card, "knows": body.knows},
        _knows_said,
        _watch,
        writes=the_draft,
        label="Reader knows this",
    ),
    AuthoredRoute(
        "/api/review/reader/forgets",
        176,
        Forgets,
        build_reader_known,
        lambda body: {"draft": draft_of(body), "card": body.card, "forgets": body.forgets},
        _forgets_said,
        _watch,
        writes=the_draft,
        label="Take a known word off",
    ),
)
