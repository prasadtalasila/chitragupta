"""The parsed passage a coverage search snippet came from, so See source
opens the paper there. Chosen when the report is filed, in `/api/paper`'s
passage order, and named by digest so the overlay finds it again."""

import re
from typing import TypedDict

from chitragupta.core.draft import retrieval
from chitragupta.core.draft.paper_passages import paper_passages, passage_digest
from chitragupta.core.refusals import NotFound

_WORD = re.compile(r"[a-z0-9]+")


class CoveragePassage(TypedDict):
    page: int
    index: int
    digest: str


def _clean(text: str) -> str:
    return retrieval._clean_window(text)  # pylint: disable=protected-access


def _words(text: str) -> set[str]:
    return set(_WORD.findall(text.casefold()))


def snippet_passage(citekey: str, snippet: str, title: str) -> CoveragePassage | None:
    """The passage sharing the most of the snippet's words, or None when no
    passage shares at least half of them or the paper has no passages."""
    text = _clean(snippet)
    if title and text.startswith(_clean(title)):
        text = text[len(_clean(title)) :]
    wanted = _words(text)
    try:
        passages = paper_passages(citekey)["passages"]
    except NotFound:
        return None
    best, shared = None, 0
    for index, passage in enumerate(passages):
        count = len(wanted & _words(_clean(passage["text"])))
        if count > shared:
            best, shared = index, count
    if best is None or not wanted or shared * 2 < len(wanted):
        return None
    chosen = passages[best]
    return CoveragePassage(page=chosen["page"], index=best, digest=passage_digest(chosen["text"]))
