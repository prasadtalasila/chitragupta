"""sentence-transformers embeddings persisted in a Chroma collection. Incremental: each chunk
records a hash of the *text* that produced it (not the PDF bytes, since a re-parse can change the
text), and a changed doc is deleted then reinserted so a shrunk chunk count leaves no orphans.
"""

import logging
import re
from typing import Any, Literal, TypedDict

from chitragupta.core import chroma_paging, events, ledger_citable
from chitragupta.core import config
from chitragupta.core.corpus import logging_setup
from chitragupta.core.corpus.enrich import _index_reader, _rerank
from chitragupta.core.corpus.enrich._index_reader import IndexNotBuilt
from chitragupta.core.corpus.enrich.corpus import CorpusDoc
from chitragupta.core.corpus.enrich.embed_text import (
    chunk_text,
    get_text,
    hash_text,
    strip_image_refs,
)

__all__ = [
    "IndexNotBuilt",
    "chunk_text",
    "get_text",
    "hash_text",
    "strip_image_refs",
    "collection_name",
    "get_client_and_model",
    "build_index",
    "reopen",
    "search",
]

# Fixed name, so it stays inside the "chitragupta" logger tree logging_setup.configure() pins.
logger = logging.getLogger("chitragupta.enrich.embed_index")

_COLLECTION_PREFIX = "corpus"

Outcome = Literal["embedded", "unchanged", "no_text"]


# A partial line: `cli/` writes it with no newline, and `EmbedDone` ends it.
class EmbedReached(TypedDict):
    kind: Literal["embed_reached"]
    position: int
    total: int
    citekey: str


class EmbedDone(TypedDict):
    kind: Literal["embed_done"]
    outcome: Outcome
    chunks: int


def collection_name() -> str:
    """Public so `chitragupta/core/review/overlap_embed.py` asks rather than recomputing the rule.
    Namespaced by model: a shared collection would error after a swap to other dimensions, or
    silently serve the old model's vectors.
    """
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", config.EMBEDDING_MODEL).strip("-.")
    return f"{_COLLECTION_PREFIX}-{slug}"[:63].rstrip("-.")


def get_client_and_model() -> tuple[Any, Any]:
    import chromadb
    from sentence_transformers import SentenceTransformer

    config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    model = SentenceTransformer(config.EMBEDDING_MODEL)
    return client, model


def _refresh_stale_title(collection, doc: CorpusDoc, existing: dict) -> None:
    """A title-only edit doesn't need a re-encode, so the title stays out of the `text_hash`
    check.
    """
    stale_titles = [m.get("title") != doc.title for m in existing["metadatas"]]
    if any(stale_titles):
        collection.update(
            ids=existing["ids"],
            metadatas=[{**m, "title": doc.title} for m in existing["metadatas"]],
        )


def _done(outcome: Outcome, chunks: int) -> tuple[int, Outcome]:
    events.emit(EmbedDone(kind="embed_done", outcome=outcome, chunks=chunks))
    return chunks, outcome


def _embed_doc(doc: CorpusDoc, position: int, total: int, collection, model) -> tuple[int, str]:
    """Returns (n_chunks, outcome), outcome one of "embedded"/"unchanged"/"no_text"."""
    # Events, not logging_setup.say(): the citekey is reported before the work and the outcome ends
    # the same line.
    events.emit(
        EmbedReached(kind="embed_reached", position=position, total=total, citekey=doc.citekey)
    )

    text = get_text(doc) or ""
    text_hash = hash_text(text)
    # Queried by citekey, which every collection carries, so an index built before #57 keeps
    # working.
    existing = collection.get(where={"citekey": doc.citekey})
    if existing["ids"] and all(m.get("text_hash") == text_hash for m in existing["metadatas"]):
        _refresh_stale_title(collection, doc, existing)
        return _done("unchanged", len(existing["ids"]))
    # Before the no-text return too: the orphan prune keeps a citekey still in the corpus.
    if existing["ids"]:
        collection.delete(ids=existing["ids"])

    chunks = chunk_text(text)
    if not chunks:
        return _done("no_text", 0)

    embeddings = model.encode(chunks, show_progress_bar=False).tolist()
    ids = [f"{doc.citekey}::{i}" for i in range(len(chunks))]
    metadatas = [
        {"citekey": doc.citekey, "title": doc.title, "text_hash": text_hash} for _ in chunks
    ]
    collection.upsert(ids=ids, documents=chunks, embeddings=embeddings, metadatas=metadatas)
    return _done("embedded", len(chunks))


def build_index(docs: list[CorpusDoc]) -> dict[str, int]:
    """Returns {citekey: n_chunks}. Reports each document as it is *reached*, not as it finishes, so
    a slow document doesn't look like a hang (#50).
    """
    client, model = get_client_and_model()
    collection = client.get_or_create_collection(collection_name())

    counts = {}
    tallies = {"embedded": 0, "unchanged": 0, "no_text": 0}
    try:
        for position, doc in enumerate(docs, start=1):
            n_chunks, outcome = _embed_doc(doc, position, len(docs), collection, model)
            counts[doc.citekey] = n_chunks
            tallies[outcome] += 1
    except KeyboardInterrupt:
        logging_setup.say(
            logger,
            f"\n  interrupted after {len(counts)}/{len(docs)} document(s) "
            "-- what is embedded is kept; re-run to continue.",
            level=logging.WARNING,
        )
        raise

    # Prune chunks of citekeys that left the ledger: upsert never removes them. Only after a
    # complete pass, and never with an empty `docs`, which more likely means a wrong project than a
    # corpus gone to zero. Read in pages: one `get` is capped by SQLite's bound-variable limit. The
    # delete stays whole: pruning inside the paging loop would move unread rows.
    orphaned_ids = []
    if docs:
        current_citekeys = {doc.citekey for doc in docs}
        everything = chroma_paging.all_rows(collection, include=["metadatas"])
        orphaned_ids = [
            chunk_id
            for chunk_id, metadata in zip(everything["ids"], everything["metadatas"])
            if metadata.get("citekey") not in current_citekeys
        ]
        if orphaned_ids:
            collection.delete(ids=orphaned_ids)

    logging_setup.say(
        logger,
        f"  {len(docs)} document(s): {tallies['embedded']} embedded, "
        f"{tallies['unchanged']} unchanged, {tallies['no_text']} with no text -- "
        f"{sum(counts.values())} chunk(s) in the index"
        + (
            f", {len(orphaned_ids)} orphaned chunk(s) from departed citekeys removed"
            if orphaned_ids
            else ""
        ),
    )
    return counts


def reopen() -> None:
    """The next search opens an index another process wrote since, which an open client does not
    see; the model stays loaded. Never without a change: chromadb does not free a client it reopens.
    """
    from chitragupta.core import overlap_chroma

    if not _index_reader.rebuilt():
        return
    _index_reader.forget_client()
    overlap_chroma.forget_open_indexes()


def _hits(raw: dict, snippet_chars: int, whole: bool) -> list[dict]:
    # The reranker judges the *truncated* snippet, so `snippet_chars` narrows its evidence too;
    # deliberate, so the returned text is what was ranked.
    hits = [
        {**metadata, "snippet": doc_text[:snippet_chars], "distance": distance}
        for doc_text, metadata, distance in zip(
            raw["documents"][0], raw["metadatas"][0], raw["distances"][0]
        )
    ]
    if whole:
        for hit, doc_text, chunk_id in zip(hits, raw["documents"][0], raw["ids"][0]):
            hit |= {"chunk": doc_text, "index": int(chunk_id.rpartition("::")[2])}
    return hits


def search(
    query: str,
    k: "int | None" = None,
    snippet_chars: int = 500,
    whole: bool = False,
    citekeys: "set[str] | None" = None,
) -> list[dict]:
    """Same result shape as `chitragupta.core.corpus.retrieval.search()`; rows whose PDF is missing
    or unparsed are dropped (#1118).

    The per-citekey cap is applied to the over-fetched list *before* truncating to k, so a dominant
    paper's excess promotes another paper's chunk. The cross-encoder reorders before that cap, never
    after (#380): only then can reranking change which document survives.

    `whole` adds the untruncated `chunk` and its `index` in the paper, and changes no ranking.
    `citekeys`, never empty, limits the search itself: filtering its results would leave few.
    """
    collection, model = _index_reader.open_for_search()
    k = config.EMBED_TOP_K if k is None else k
    query_embedding = model.encode([query], show_progress_bar=False).tolist()
    raw = collection.query(
        query_embeddings=query_embedding,
        n_results=k * config.EMBED_OVERFETCH_MULTIPLIER,
        where=None if citekeys is None else {"citekey": {"$in": sorted(citekeys)}},
    )

    hits = _hits(raw, snippet_chars, whole)
    # Unparsed rows' chunks outlive a status change (#1118); dropped before the reranker spends
    # anything on them.
    unparsed = ledger_citable.unparsed_on_this_host()
    hits = [hit for hit in hits if hit["citekey"] not in unparsed]
    if config.RERANK:
        hits = _rerank.rerank(query, hits)

    results = []
    per_source = {}
    for hit in hits:
        citekey = hit["citekey"]
        if per_source.get(citekey, 0) >= config.EMBED_MAX_PASSAGES_PER_SOURCE:
            continue
        per_source[citekey] = per_source.get(citekey, 0) + 1
        results.append(hit)
        if len(results) == k:
            break
    return results
