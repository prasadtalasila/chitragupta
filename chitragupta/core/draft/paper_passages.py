"""A parsed paper as the webapp's reader shows it: the passage ladder's passages, unchanged and in
its order. Writes nothing.
"""

import hashlib
import math
import re
from collections.abc import Sequence
from typing import NotRequired, TypedDict

from chitragupta.core import results
from chitragupta.core.citekey_safety import citekey_problem
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus import passages
from chitragupta.core.draft._passage_at import Point, Selection, passage_at
from chitragupta.core.corpus.passages import Passage, Source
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


def _boxed(citekey: str) -> tuple[PaperPayload, list[list[float] | None]]:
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
    payload = PaperPayload(
        citekey=citekey,
        title=row[0],
        status=row[1],
        source=found[0].source if found else None,
        reason=reason,
        passages=[_passage(each) for each in found],
    )
    return payload, [each.box for each in found]


def paper_passages(citekey: str) -> PaperPayload:
    return _boxed(citekey)[0]


# Not on `PaperPayload`: `/api/paper` keeps its shape, and its validator sits in the page's initial
# bundle.
class PaperDocument(PaperPayload, Envelope, results.Noted):
    # `focus`, with `--passage`, or `--at` when one passage is there: that passage's index in the
    # whole paper. `box`, with `focus`: its place on its page, None when the parse gave none.
    # `first`, with `--passage`, `--page` or that one passage: the index of `passages[0]`, so a
    # window keeps a pick's indexes. `selection`, only with `--at`: how many passages are there.
    focus: NotRequired[int]
    box: NotRequired[list[float] | None]
    first: NotRequired[int]
    selection: NotRequired[Selection]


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


def _point(raw: str) -> Point:
    try:
        x, y = (float(part) for part in raw.split(","))
    except ValueError:
        x = y = math.nan
    if not (math.isfinite(x) and math.isfinite(y)):
        raise UsageRefused("--at takes X,Y in PDF points.")
    return x, y


def _sense(passage: str | None, page: int | None, at: Sequence[str], words: str | None) -> None:
    if page is not None and passage is not None:
        raise UsageRefused("Give --page or --passage, not both.")
    if at and page is None:
        raise UsageRefused("Give --page with --at.")
    if words is not None and not at:
        raise UsageRefused("Give --at with --words.")


@results.command(
    Invocation(
        "draft paper",
        Positional("citekey"),
        Option("passage", "--passage"),
        Option("context", "--context", kind="int", default=0),
        Option("page", "--page", kind="int"),
        Option("at", "--at", kind="append"),
        Option("words", "--words"),
    )
)
def build_paper(  # pylint: disable=too-many-arguments
    citekey: str,
    *,
    passage: str | None = None,
    context: int = 0,
    page: int | None = None,
    at: Sequence[str] = (),
    words: str | None = None,
) -> PaperDocument:
    _sense(passage, page, at, words)
    points = [_point(raw) for raw in at]
    payload, boxes = _boxed(citekey)
    document = PaperDocument(**payload)  # type: ignore[typeddict-item]
    whole = document["passages"]
    if passage is not None:
        focus, first = _window(whole, passage, context)
        shown = whole[first : focus + context + 1]
        document.update(passages=shown, focus=focus, box=boxes[focus], first=first)
    elif page is not None and points:
        selection, index = passage_at(whole, boxes, page, points, words)
        document.update(passages=[], selection=selection)
        if index is not None:
            document.update(passages=[whole[index]], focus=index, box=boxes[index], first=index)
    elif page is not None:
        first, last = _on_page(document, page)
        document.update(passages=whole[first : last + 1], first=first)
    return document
