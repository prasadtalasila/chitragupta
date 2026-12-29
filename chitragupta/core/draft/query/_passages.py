"""The passages a query result shows, numbered as the reader and a pick number them.

The BM25 passage index numbers by the corpus parse alone, so it cannot name a passage here.
"""

from collections.abc import Callable
from typing import Literal, NamedTuple, TypedDict

from chitragupta.core.corpus.retrieval import scoring as retrieval_scoring
from chitragupta.core.draft.dossier._picks import CHANGED
from chitragupta.core.draft.paper_passages import paper_passages, passage_digest
from chitragupta.core.corpus.passages import structural_passages
from chitragupta.core.corpus.retrieval.passages_cache import passage_stats
from chitragupta.core.draft.retrieve import evidence
from chitragupta.core.refusals import Conflict, NotFound

Mode = Literal["keyword", "semantic"]
Kind = Literal["passage", "window", "chunk"]

PASSAGES_PER_PAPER = 3


# How the page names a passage: it never sends the text.
class PassageRef(TypedDict):
    citekey: str
    kind: Kind
    index: int
    digest: str


class QueryPassage(PassageRef):
    # Counts from 1 over the whole result.
    number: int
    text: str
    page: int | None
    pickable: bool


def ref_of(passage: QueryPassage) -> PassageRef:
    return PassageRef(
        citekey=passage["citekey"],
        kind=passage["kind"],
        index=passage["index"],
        digest=passage["digest"],
    )


class Shown(NamedTuple):
    citekey: str
    kind: Kind
    index: int
    text: str
    page: int | None


def numbered(number: int, shown: Shown) -> QueryPassage:
    return QueryPassage(
        citekey=shown.citekey,
        kind=shown.kind,
        index=shown.index,
        digest=passage_digest(shown.text),
        number=number,
        text=shown.text,
        page=shown.page,
        pickable=shown.kind == "passage",
    )


def by_paper(shown: list[Shown]) -> dict[str, list[QueryPassage]]:
    found: dict[str, list[QueryPassage]] = {}
    for number, each in enumerate(shown, 1):
        found.setdefault(each.citekey, []).append(numbered(number, each))
    return found


def _scores(papers: dict[str, list], terms: list[str]) -> dict[str, list[tuple[float, int]]]:
    """Per paper, (-score, index), so a sort puts the best first and the earlier of a tie."""
    index = {
        (citekey, stat["i"]): stat
        for citekey, passages in papers.items()
        for stat in passage_stats(passages)
    }
    found: dict[str, list[tuple[float, int]]] = {}
    for (citekey, i), score in retrieval_scoring.bm25_scores(index, terms).items():
        found.setdefault(citekey, []).append((-score, i))
    return found


def best_passages(ranked: list[str], terms: list[str], query: str) -> dict[str, list[QueryPassage]]:
    """A paper with no matching numbered passage shows its evidence windows, which have no
    number and cannot be picked.
    """
    papers = {citekey: structural_passages(citekey) or [] for citekey in ranked}
    scores = _scores(papers, terms)
    shown: list[Shown] = []
    for citekey in ranked:
        best = sorted(scores.get(citekey, []))[:PASSAGES_PER_PAPER]
        if best:
            passages = papers[citekey]
            shown += [
                Shown(citekey, "passage", i, passages[i].text, passages[i].page) for _, i in best
            ]
        else:
            shown += _windows(citekey, query)
    return by_paper(shown)


def _windows(citekey: str, query: str) -> list[Shown]:
    return [
        Shown(citekey, "window", i, text, None) for i, text in enumerate(evidence(citekey, query))
    ]


def _read_passages(citekey: str, _query: str) -> list[Shown]:
    # A whole page is no passage, so a paper that lost its sidecar has none.
    return [
        Shown(citekey, "passage", i, each["text"], each["page"])
        for i, each in enumerate(paper_passages(citekey)["passages"])
        if each["quotable"]
    ]


def _read_windows(citekey: str, query: str) -> list[Shown]:
    try:
        return _windows(citekey, query)
    except KeyError as exc:
        raise NotFound(exc.args[0]) from exc


def _read_chunks(citekey: str, _query: str) -> list[Shown]:
    from chitragupta.core.corpus.enrich.corpus import build_corpus
    from chitragupta.core.corpus.enrich.embed_text import chunk_text, get_text

    doc = next((doc for doc in build_corpus() if doc.citekey == citekey), None)
    if doc is None:
        raise NotFound(f"{citekey} is not in the corpus")
    chunks = chunk_text(get_text(doc) or "")
    return [Shown(citekey, "chunk", i, text, None) for i, text in enumerate(chunks)]


_READERS: dict[Kind, Callable[[str, str], list[Shown]]] = {
    "passage": _read_passages,
    "window": _read_windows,
    "chunk": _read_chunks,
}


def resolve(query: str, refs: list[PassageRef]) -> list[QueryPassage]:
    """The text is read again here, never taken from the caller."""
    read: dict[tuple[str, Kind], list[Shown]] = {}
    found = []
    for number, ref in enumerate(refs, 1):
        key = (ref["citekey"], ref["kind"])
        if key not in read:
            read[key] = _READERS[ref["kind"]](ref["citekey"], query)
        if not 0 <= ref["index"] < len(read[key]):
            raise Conflict(CHANGED)
        passage = numbered(number, read[key][ref["index"]])
        if passage["digest"] != ref["digest"]:
            raise Conflict(CHANGED)
        found.append(passage)
    return found
