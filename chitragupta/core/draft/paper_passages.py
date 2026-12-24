"""A parsed paper as the webapp's reader shows it: the passage ladder's passages, unchanged and in
its order. Writes nothing.
"""

import hashlib
import re
from typing import NotRequired, TypedDict

from chitragupta.core import results
from chitragupta.core.citekey_safety import citekey_problem
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import passages
from chitragupta.core.draft.passages import Passage, Source
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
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


# Not on `PaperPayload`: `/api/paper` keeps its shape, and its validator sits in the page's initial
# bundle.
class PaperDocument(PaperPayload, Envelope, results.Noted):
    # `focus`, only with `--passage`: the named passage's index in the whole paper. `first`, with
    # `--passage` or `--page`: the index of `passages[0]`, so a window keeps a pick's indexes.
    focus: NotRequired[int]
    first: NotRequired[int]


DIGEST = re.compile(r"^[0-9a-f]{8,64}$")
NOT_A_DIGEST = "The digest is 8 to 64 lowercase hex digits, as `draft paper` prints them."
GONE = (
    "This passage is no longer in the paper: it was re-parsed since. "
    "Leave out --passage to see the whole paper."
)


def passage_digest(text: str) -> str:
    """What a pick names a passage's text by."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _window(found: list[PaperPassage], digest: str, context: int) -> tuple[int, int]:
    """(focus, first) for the passage whose digest starts with `digest`."""
    if not DIGEST.match(digest):
        raise UsageRefused(NOT_A_DIGEST)
    if context < 0:
        raise UsageRefused("--context counts passages either side: 0 or more.")
    for focus, passage in enumerate(found):
        if passage_digest(passage["text"]).startswith(digest):
            return focus, max(0, focus - context)
    raise UsageRefused(GONE)


def _on_page(document: PaperPayload, page: int) -> tuple[int, int]:
    """The first and last index on `page`: a passage between them may carry no page."""
    found, reason = document["passages"], document["reason"]
    indexes = [index for index, passage in enumerate(found) if passage["page"] == page]
    if not indexes:
        why = f": {reason}" if reason and not found else ""
        raise UsageRefused(f"This paper has no passage on page {page}{why}.")
    return indexes[0], indexes[-1]


@results.command(
    Invocation(
        "draft paper",
        Positional("citekey"),
        Option("passage", "--passage"),
        Option("context", "--context", kind="int", default=0),
        Option("page", "--page", kind="int"),
    )
)
def build_paper(
    citekey: str, *, passage: str | None = None, context: int = 0, page: int | None = None
) -> PaperDocument:
    if page is not None and passage is not None:
        raise UsageRefused("Give --page or --passage, not both.")
    document = PaperDocument(**paper_passages(citekey))  # type: ignore[typeddict-item]
    if passage is not None:
        focus, first = _window(document["passages"], passage, context)
        document.update(
            passages=document["passages"][first : focus + context + 1], focus=focus, first=first
        )
    if page is not None:
        first, last = _on_page(document, page)
        document.update(passages=document["passages"][first : last + 1], first=first)
    return document
