"""`draft retrieve`'s builders: `search` ranks, `evidence` zooms in.

`search` ranks documents; `evidence` is an optional lookup inside one
already worth attention (docs/REJECTION.md says why a mandatory `triage`
pass was rejected). The ranking and `_windows` stay in `retrieval.py`.
"""

import sqlite3
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import collection_filter, events, results
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import figure_refs, passages, retrieval_added, retrieval_iterative
from chitragupta.core.draft.figure_refs import FigureRefs
from chitragupta.core.draft.retrieval import _full_text, _windows, query_terms, rank
from chitragupta.core.draft.retrieval import short_query_terms
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.ledger_citable import PARSED
from chitragupta.core.refusals import NotFound, UsageRefused

EVIDENCE_CHARS = 600
EVIDENCE_WINDOWS = 2

DOCUMENT = "document"
PASSAGE = "passage"
SHOWN = "retrieve_shown"


class YPrevRefused(UsageRefused):
    """`--y-prev` with `--unit passage`: refused, not ignored, since
    `--y-prev` merges on citekey and passages make that key mean something
    else. Exit 1, as before the split."""

    exit_code = 1


class SearchHit(TypedDict):
    citekey: str
    title: str | None
    score: float
    text: str
    page: int | None
    passage_index: int | None
    figures: FigureRefs | None
    figures_next: list[str]


class RetrieveSearchPayload(Envelope, results.Noted):
    query: str
    terms: list[str]
    unit: str
    collection: str | None
    y_prev_truncated: bool
    missing_parsed: int
    without_sidecar: int
    results: list[SearchHit]
    chars: int
    logged: str | None
    log_error: str | None


class RetrieveEvidencePayload(Envelope, results.Noted):
    query: str
    citekey: str
    passages: list[str]
    passage_figures: list[FigureRefs]
    chars: int
    logged: str | None
    log_error: str | None


# What was shown before `--log` writes, so a write that fails or is cut
# short still follows the results it measures.
class RetrieveShown(TypedDict):
    kind: Literal["retrieve_shown"]
    payload: RetrieveSearchPayload | RetrieveEvidencePayload


# An unparsed citekey raises `KeyError`, like a missing one (#1118); a parsed
# row whose text file is gone returns `[]`. Reads `parsed_path`, not
# `passages.py`, so the text is what BM25 ranked.
def evidence(
    citekey: str, query: str, chars: int = EVIDENCE_CHARS, windows: int = EVIDENCE_WINDOWS
) -> list[str]:
    # The citekey is checked first, so an unknown key is reported even
    # when the query tokenizes to nothing.
    with ledger.reading() as con:
        # _full_text addresses columns by name; the connection closes after this read.
        con.row_factory = sqlite3.Row
        row = con.execute(
            "SELECT title, parsed_path, status FROM items WHERE citekey = ?", (citekey,)
        ).fetchone()
    if row is None:
        raise KeyError(f"{citekey} is not in the ledger")
    if row["status"] != PARSED:  # not citable, and no text to read (#1118)
        raise KeyError(f"{citekey} has no parsed PDF (status {row['status']})")
    # `search`'s own terms, added words included (#953, #1232): a paper
    # ranked on "digital twin" for `DT` must have a window for `DT` too.
    terms = set(query_terms(query)[0])
    if not terms:
        return []
    return _windows(_full_text(row), terms, width=chars, count=windows)


def _announced(query: str) -> tuple[str, list[str]]:
    """The notes every call starts with; returns what `--log` records as
    `expanded`, and the terms the query is ranked on. The ledger is asked
    first, so a missing or unsynced one is refused before any note."""
    ledger.read_connection().close()
    # Names any single-character query word, which ranking can never see
    # (the floor is 2 since #790), so an empty or thinned result is explained.
    dropped = short_query_terms(query)
    if dropped:
        events.note(f"  [note] too short to search on (dropped): {', '.join(dropped)}")
    # A result surfacing on an untyped word is otherwise inexplicable (#789,
    # #1232); the same string goes to `--log` (`query_terms`, #953).
    terms, added = query_terms(query)
    return retrieval_added.announce(added), terms


def _logged(draft: str | None, entry: dict) -> tuple[str | None, str | None]:
    """--log's dossier bookkeeping: (path, None) or (None, the error).

    A measurement is worth less than the retrieval it measures, so a
    failed write (OSError too: read-only content/, full disk) is reported,
    never allowed to discard paid-for results.
    """
    if not draft:
        return None, None
    from chitragupta.core.draft import dossier

    try:
        return str(dossier.log_retrieval(Path(draft), **entry)), None
    except (dossier.DossierError, OSError) as exc:
        return None, str(exc)


def _document_hits(query: str, k: int, chars: int, collection, y_prev) -> dict:
    if y_prev:
        found, truncated, missing = retrieval_iterative.search_iterative(
            query, y_prev, k=k, snippet_chars=chars, collection=collection
        )
    else:
        (found, missing), truncated = rank(query, k, chars, collection), False
    resolver = figure_refs.Resolver()
    hits = [
        SearchHit(
            citekey=r.citekey,
            title=r.title,
            score=r.score,
            text=r.snippet,
            page=None,
            passage_index=None,
            figures=resolver.resolve(r.citekey, r.snippet),
            figures_next=[],
        )
        for r in found
    ]
    return {
        "y_prev_truncated": truncated,
        "missing_parsed": missing,
        "without_sidecar": 0,
        "results": hits,
    }


def _passage_hits(query: str, k: int, collection) -> dict:
    # Imported here so the default unit never pays for this ranker.
    from chitragupta.core.draft import retrieval_passages

    found = retrieval_passages.search_passages(query, k=k, collection=collection)
    resolver = figure_refs.Resolver()
    hits = []
    for r in found.results:
        figures = resolver.resolve(r.citekey, r.text)
        following = (passages.corpus_passages(r.citekey) or [])[r.passage_index + 1 :][:1]
        after = resolver.resolve(r.citekey, following[0].text)["cites"] if following else []
        hits.append(
            SearchHit(
                citekey=r.citekey,
                title=r.title,
                score=r.score,
                text=r.text,
                page=r.page,
                passage_index=r.passage_index,
                figures=figures,
                figures_next=[cite for cite in after if cite not in figures["cites"]],
            )
        )
    return {
        "y_prev_truncated": False,
        "missing_parsed": 0,
        "without_sidecar": found.without_sidecar,
        "results": hits,
    }


SEARCH = Invocation(
    "draft retrieve search",
    Positional("query"),
    Option("k", "--k", kind="int", default=5),
    Option("chars", "--chars", kind="int", default=500),
    Option("unit", "--unit", default=DOCUMENT),
    Option("collection", "--collection"),
    Option("y_prev", "--y-prev"),
    Option("log", "--log", kind="path"),
    Option("origin", "--origin"),
)

EVIDENCE = Invocation(
    "draft retrieve evidence",
    Positional("query"),
    Option("citekey", "--citekey"),
    Option("chars", "--chars", kind="int", default=EVIDENCE_CHARS),
    Option("windows", "--windows", kind="int", default=EVIDENCE_WINDOWS),
    Option("log", "--log", kind="path"),
    Option("origin", "--origin"),
)


@results.command(SEARCH)
@ledger.unreadable_refused()
def build_retrieve_search(
    query: str,
    *,
    k: int = 5,
    chars: int = 500,
    unit: str = DOCUMENT,
    collection: str | None = None,
    y_prev: str | None = None,
    log: str | None = None,
    origin: str | None = None,
) -> RetrieveSearchPayload:
    """Raises `NoLedger`, `UnreadableLedger` (a damaged page too), `YPrevRefused`,
    and `UsageRefused` for a collection naming none or several. Emits the notes,
    then the shown payload as `RetrieveShown`, before `--log` writes."""
    expanded, terms = _announced(query)
    if unit == PASSAGE and y_prev:
        raise YPrevRefused("--y-prev is document-unit only; drop --unit passage.")
    collection = collection_filter.resolve(collection)
    if unit == PASSAGE:
        found = _passage_hits(query, k, collection)
    else:
        found = _document_hits(query, k, chars, collection, y_prev)
    shown = RetrieveSearchPayload(
        query=query,
        terms=terms,
        unit=unit,
        collection=collection,
        **found,
        chars=sum(len(hit["text"]) for hit in found["results"]),
        logged=None,
        log_error=None,
    )
    events.emit(RetrieveShown(kind=SHOWN, payload=shown))
    entry = {
        "mode": "search",
        "query": query,
        "k": k,
        "results": len(shown["results"]),
        "chars": shown["chars"],
        "collection": collection,
        "origin": origin,
        "expanded": expanded,
    }
    logged, log_error = _logged(log, entry)
    return {**shown, "logged": logged, "log_error": log_error}


@results.command(EVIDENCE)
@ledger.unreadable_refused()
def build_retrieve_evidence(
    query: str,
    *,
    citekey: str,
    chars: int = EVIDENCE_CHARS,
    windows: int = EVIDENCE_WINDOWS,
    log: str | None = None,
    origin: str | None = None,
) -> RetrieveEvidencePayload:
    """Raises `NoLedger`, `UnreadableLedger` (a damaged page too), and
    `NotFound` for a citekey the ledger lacks or never parsed. Emits as
    `build_retrieve_search` does."""
    expanded, _terms = _announced(query)
    try:
        passages = evidence(citekey, query, chars, windows)
    except KeyError as exc:
        raise NotFound(str(exc)) from exc
    resolver = figure_refs.Resolver()
    shown = RetrieveEvidencePayload(
        query=query,
        citekey=citekey,
        passages=passages,
        passage_figures=[resolver.resolve(citekey, window) for window in passages],
        chars=sum(len(passage) for passage in passages),
        logged=None,
        log_error=None,
    )
    events.emit(RetrieveShown(kind=SHOWN, payload=shown))
    # The logged `k` is how much was asked for: `windows`, as `evidence`
    # has no `--k`; and no collection, which is `search`-only.
    entry = {
        "mode": "evidence",
        "query": query,
        "k": windows,
        "results": len(passages),
        "chars": shown["chars"],
        "collection": None,
        "origin": origin,
        "expanded": expanded,
    }
    logged, log_error = _logged(log, entry)
    return {**shown, "logged": logged, "log_error": log_error}
