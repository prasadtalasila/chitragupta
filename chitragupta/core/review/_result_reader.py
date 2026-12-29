"""What a filed `review reader` report counts for each card, as its findings stand now. Those a
person dismissed are among the settled, as in the report itself.
"""

from collections.abc import Mapping
from pathlib import Path

from chitragupta.core import events
from chitragupta.core.profile import Card
from chitragupta.core.review import _reader_filed
from chitragupta.core.review._handoff import read_draft
from chitragupta.core.review._reader_render import counts
from chitragupta.core.review._reader_report import Now, cards_of, held
from chitragupta.core.review._reader_shown import shown_now
from chitragupta.core.review._result_phrases import joined
from chitragupta.core.review.agenda import _accept

_NO_VERDICT = "That is not a verdict on the draft."


def as_it_stands(draft: Path, report: Mapping) -> tuple[dict, list[dict]]:
    """What `reader` counts, and the open findings: one error two readers found is one of them."""
    at = Now(draft, read_draft(draft)[1], _reader_filed.citable())
    accepted = _accept.accepted_ids(_accept.load(draft))
    with events.sink(lambda _: None):
        shown = shown_now(held(report), at, accepted, {})
    closed = {*shown["gone"], *shown["settled"]}
    still = {found["id"]: found for found in shown["findings"] if found["id"] not in closed}
    titles = {
        name: card.title if isinstance(card, Card) and card.title else name
        for name, card in cards_of(shown["parts"]).items()
    }
    return {**shown, "titles": titles}, list(still.values())


def reader(shown: dict, rows: list[dict]) -> str:
    said = [f"{title}: {counts(name, shown)}." for name, title in shown["titles"].items()]
    return joined(*said, "" if rows else _NO_VERDICT)
