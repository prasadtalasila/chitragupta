"""What the reader's PDF view asks the core. The PDF's bytes are `webapp/paper.py`'s."""

from typing import Annotated

from pydantic import Field

from chitragupta.core.corpus.paper_pdf import build_pdf
from chitragupta.core.draft.paper_passages import build_paper
from chitragupta.webapp._routes._reads import Count, Query, ReadRoute, Text, given

# A long selection's lines, which the page thins to this many.
MAX_PLACES = 200


class PdfInfo(Query):
    citekey: Text


class Place(Query):
    citekey: Text
    passage: Text | None = None
    page: Count | None = None
    at: Annotated[tuple[Text, ...], Field(max_length=MAX_PLACES)] = ()
    words: Text | None = None


def _place(q: Place) -> dict:
    return {
        "citekey": q.citekey,
        "at": q.at,
        **given(passage=q.passage, page=q.page, words=q.words),
    }


ROUTES = (
    ReadRoute("/api/corpus/pdf", PdfInfo, build_pdf, lambda q: {"citekey": q.citekey}),
    ReadRoute("/api/draft/paper", Place, build_paper, _place),
)
