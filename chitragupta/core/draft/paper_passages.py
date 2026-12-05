"""A parsed paper as the webapp's reader shows it: the passage ladder's
passages, unchanged and in its order. Reads the ledger read-only and
writes nothing. Standard library and core only."""

import hashlib
from typing import TypedDict

from chitragupta.core import results
from chitragupta.core.citekey_safety import citekey_problem
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import passages
from chitragupta.core.draft.passages import Passage, Source
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound, UsageRefused


class PaperPassage(TypedDict):
    page: int | None
    label: str | None
    text: str
    quotable: bool


class PaperPayload(TypedDict):
    citekey: str
    title: str | None
    status: str
    source: Source | None
    reason: str | None
    passages: list[PaperPassage]


def _passage(found: Passage) -> PaperPassage:
    text = found.text if found.text is not None else found.page_text
    return PaperPassage(
        page=found.page, label=found.label, text=text or "", quotable=found.quotable
    )


def paper_passages(citekey: str) -> PaperPayload:
    problem = citekey_problem(citekey)
    if problem:
        raise UsageRefused(f"{citekey!r} is not a usable citekey: {problem}")
    con = ledger.read_connection()
    try:
        row = con.execute(
            "SELECT title, status FROM items WHERE citekey = ?", (citekey,)
        ).fetchone()
        if row is None:
            raise NotFound(f"{citekey} is not in the corpus")
        found, reason = passages.source_passages(con, citekey)
    finally:
        con.close()
    return PaperPayload(
        citekey=citekey,
        title=row[0],
        status=row[1],
        source=found[0].source if found else None,
        reason=reason,
        passages=[_passage(each) for each in found],
    )


class PaperDocument(PaperPayload, Envelope, results.Noted):
    pass


def passage_digest(text: str) -> str:
    """What a pick names a passage's text by, and checks it against."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@results.command(Invocation("draft paper", Positional("citekey")))
def build_paper(citekey: str) -> PaperDocument:
    return PaperDocument(**paper_passages(citekey))  # type: ignore[typeddict-item]
