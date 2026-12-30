"""What a filed `review reader` report counts for each card, as its findings stand now. Those a
person dismissed are among the settled, as in the report itself.
"""

from collections.abc import Mapping
from pathlib import Path

from chitragupta.core import events
from chitragupta.core.profile.cards import DRAFT_READER, labels
from chitragupta.core.review import _reader_filed
from chitragupta.core.review.handoff import read_draft
from chitragupta.core.review.reader_of import called
from chitragupta.core.review._reader_report import Now, held, unshown
from chitragupta.core.review.agenda import _accept
from chitragupta.core.review.reader import counts, shown_now
from chitragupta.core.review.results_view._phrases import joined

_NO_VERDICT = "That is not a verdict on the draft."


def _found_by(key: str, shown: Mapping, titles: Mapping[str, str]) -> str:
    """Said only once two cards have been read: one error two readers found is one row."""
    if len(titles) == 1:
        return ""
    cards = dict.fromkeys(found["card"] for found in shown["findings"] if found["id"] == key)
    named = [called(card) if card == DRAFT_READER else titles[card] for card in cards]
    return f" found by {', '.join(named)}"


def as_it_stands(draft: Path, report: Mapping) -> tuple[dict, list[dict]]:
    """What `reader` counts, and the open findings: one error two readers found is one of them."""
    keys, readable = _reader_filed.citable()
    at, filed = Now(draft, read_draft(draft)[1], keys), held(report)
    accepted = _accept.accepted_ids(_accept.load(draft))
    with events.sink(lambda _: None):
        shown, known = shown_now(filed, at, accepted, {}), labels()
    closed = {*shown["gone"], *shown["settled"]}
    still = {found["id"]: found for found in shown["findings"] if found["id"] not in closed}
    titles = {part["card"]: known.get(part["card"], part["card"]) for part in shown["parts"]}
    hidden = unshown(len(filed.findings) - len(shown["findings"]), readable)
    rows = [{**found, "found_by": _found_by(key, shown, titles)} for key, found in still.items()]
    return {**shown, "titles": titles, "unshown": hidden}, rows


def reader(shown: dict, rows: list[dict]) -> str:
    said = [f"{title}: {counts(name, shown)}." for name, title in shown["titles"].items()]
    return joined(*said, shown["unshown"], "" if rows else _NO_VERDICT)
