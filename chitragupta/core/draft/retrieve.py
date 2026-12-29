"""`draft retrieve`'s builders: `search` ranks documents; `evidence` looks inside one already worth
attention.
"""

import sqlite3
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import collection_filter, events, results
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import figure_refs
from chitragupta.core.corpus.retrieval import added as retrieval_added
from chitragupta.core.draft.figure_refs import FigureRefs
from chitragupta.core.corpus.retrieval import _full_text, _windows, query_terms
from chitragupta.core.draft.retrieve_hits import SearchHit, document_hits, passage_hits
from chitragupta.core.corpus.retrieval import short_query_terms
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.ledger_citable import PARSED
from chitragupta.core.refusals import NotFound, Refusal, UsageRefused

EVIDENCE_CHARS = 600
EVIDENCE_WINDOWS = 2

DOCUMENT = "document"
PASSAGE = "passage"
SHOWN = "retrieve_shown"


class YPrevRefused(UsageRefused):
    """Refused, not ignored: `--y-prev` merges on citekey, and passages make that key mean something
    else. Exit 1.
    """

    exit_code = 1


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


# Emitted before `--log` writes, so a write that fails still follows the results it measures.
class RetrieveShown(TypedDict):
    kind: Literal["retrieve_shown"]
    payload: RetrieveSearchPayload | RetrieveEvidencePayload


# An unparsed citekey raises `KeyError`, like a missing one; a parsed row whose text file is gone
# returns `[]`. Reads `parsed_path`, not `passages.py`, so the text is what BM25 ranked.
def evidence(
    citekey: str, query: str, chars: int = EVIDENCE_CHARS, windows: int = EVIDENCE_WINDOWS
) -> list[str]:
    # The citekey is checked first, so an unknown key is reported even when the query tokenizes to
    # nothing.
    with ledger.reading() as con:
        con.row_factory = sqlite3.Row
        row = con.execute(
            "SELECT title, parsed_path, status, citekey IN (SELECT citekey FROM stale_citekeys)"
            " AS stale FROM items WHERE citekey = ?",
            (citekey,),
        ).fetchone()
    if row is None:
        raise KeyError(f"{citekey} is not in the ledger")
    if row["stale"]:
        raise KeyError(f"{citekey} is no longer in the bib file: the last sync found it gone")
    if row["status"] != PARSED:  # not citable, and no text to read
        raise KeyError(f"{citekey} has no parsed PDF (status {row['status']})")
    # `search`'s own terms, added words included: a paper ranked on "digital twin" for `DT` must
    # have a window for `DT` too.
    terms = set(query_terms(query)[0])
    if not terms:
        return []
    return _windows(_full_text(row), terms, width=chars, count=windows)


def announced(query: str) -> tuple[str, list[str]]:
    """Returns what `--log` records as `expanded`, and the terms the query is ranked on. The ledger
    is asked first, so a missing one is refused before any note.
    """
    ledger.read_connection().close()
    dropped = short_query_terms(query)
    if dropped:
        events.note(f"  [note] too short to search on (dropped): {', '.join(dropped)}")
    # A result surfacing on an untyped word is otherwise inexplicable; the same string goes to
    # `--log`.
    terms, added = query_terms(query)
    return retrieval_added.announce(added), terms


def _logged(draft: str | None, entry: dict) -> tuple[str | None, str | None]:
    """(path, None) or (None, the error). A failed write is reported, never allowed to discard the
    results.
    """
    if not draft:
        return None, None
    from chitragupta.core.draft import dossier

    path = Path(draft)
    try:
        # A mistyped path would otherwise make a dossier that `status --all` lists as orphaned.
        if not path.is_file() and not dossier.dossier_dir(path).is_dir():
            return None, f"No draft at {draft} and no dossier for it; check the --log path."
        return str(dossier.log_retrieval(path, **entry)), None
    except (Refusal, OSError) as exc:
        return None, str(exc)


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
    Option("section", "--section"),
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
    section: str | None = None,
) -> RetrieveSearchPayload:
    """Emits the notes, then the shown payload as `RetrieveShown`, before `--log` writes."""
    expanded, terms = announced(query)
    if unit == PASSAGE and y_prev:
        raise YPrevRefused("--y-prev is document-unit only; drop --unit passage.")
    collection = collection_filter.resolve(collection)
    if unit == PASSAGE:
        found = passage_hits(query, k, collection)
    else:
        found = document_hits(query, k, chars, collection, y_prev)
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
        "section": section,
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
    """Raises `NotFound` for a citekey the ledger lacks or never parsed. Emits as
    `build_retrieve_search` does.
    """
    expanded, _terms = announced(query)
    try:
        passages = evidence(citekey, query, chars, windows)
    except KeyError as exc:
        raise NotFound(exc.args[0]) from exc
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
    # The logged `k` is how much was asked for: `windows`, as `evidence` has no `--k`.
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
