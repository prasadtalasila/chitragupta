"""The only module in tier 3 that reaches the optional embedding stack.

`chromadb` and `sentence-transformers` come from the `enrich` extra. Every
other part of tier 3 (overlap_align, overlap_segments, overlap_embed) is
stdlib-only, so it is testable with no model present; only what is here
has to be probed for.
"""

from typing import Any

from chitragupta.core import chroma_paging
from chitragupta.core import config


def optional_stack() -> tuple[Any, Any] | None:
    """`(chromadb, SentenceTransformer)`, or `None` if the enrich
    extra is not installed.

    `embed_index.get_client_and_model()` raises uncaught and `mkdir`s
    `content/chroma/`, so it cannot serve as an availability probe.
    """
    try:
        import chromadb
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return None
    return chromadb, SentenceTransformer


def built_collection(chromadb_module) -> Any:
    """The corpus collection for the configured embedding model, or
    `None` when it does not exist or is empty.

    Not `get_or_create_collection`: an empty collection would make "enrich
    never ran" look like a tier that found nothing. Not a caught
    `get_collection` either: chroma's not-found exception type has changed
    across releases. Asking what exists needs neither.
    """
    if not config.CHROMA_DIR.is_dir():
        return None
    _forget_open_indexes()
    collection = existing_collection(chromadb_module.PersistentClient(path=str(config.CHROMA_DIR)))
    return collection if collection is not None and collection.count() else None


# chromadb keeps one open index per directory for the life of the process,
# and it does not see what another process's `enrich` added since: a
# long-running caller (the webapp) would query the index as it was (#1269 T2).
def _forget_open_indexes() -> None:
    try:
        from chromadb.api.client import SharedSystemClient
    except ImportError:
        return
    SharedSystemClient.clear_system_cache()


def existing_collection(client) -> Any:
    """The configured model's collection through `client`, or `None`;
    asked, never created. Shared with `embed_index.search()` (#853).
    """
    from chitragupta.core.corpus.enrich import embed_index

    wanted = embed_index.collection_name()
    # chromadb 0.5 lists objects, 1.0 bare names; both handled, no pin.
    names = {getattr(existing, "name", existing) for existing in client.list_collections()}
    return client.get_collection(wanted) if wanted in names else None


def corpus_key() -> str:
    """The Chroma collection name tier 3 would read or write right now,
    without importing `chitragupta/core/corpus/enrich/` directly.

    Costs nothing and works without the enrich group; `recheck` records it
    so a baseline can tell a model change from an edit.
    """
    from chitragupta.core.corpus.enrich import embed_index

    return embed_index.collection_name()


class Embedder:
    """The sentence-transformers model, loaded on first use.

    Lazy: a scan with no dossier must not pay hundreds of MB to find it has
    nothing to do. Encoding and comparing are separate calls so each source
    is encoded once per draft, not once per citing section; they are also
    the seams a test replaces. This module imports numpy only inside
    functions and converts what it is given, so a fake may return plain
    lists.
    """

    def __init__(self, model=None) -> None:
        self._model = model

    @property
    def model(self) -> Any:
        if self._model is None:
            from chitragupta.core.corpus.enrich import embed_index

            _client, self._model = embed_index.get_client_and_model()
        return self._model

    def encode(self, texts: list[str]) -> Any:
        # Normalized, so a dot product is the cosine.
        return self.model.encode(texts, show_progress_bar=False, normalize_embeddings=True)

    def encode_lists(self, texts: list[str]) -> list[list[float]]:
        """`encode`, as plain lists -- what `collection.query` takes."""
        return self.encode(texts).tolist()

    def similarity(self, left, right) -> list[list[float]]:
        """The cosine matrix between two already-encoded batches."""
        return (left @ right.T).tolist()


def source_vectors(collection, citekey: str) -> Any:
    """Every chunk vector `collection` holds for `citekey`, as an
    `(n_chunks, dim)` float64 array; `(0, 0)` when it holds none.

    Paged, and ended by an empty page rather than a short one (#583).
    """
    import numpy as np

    rows: list = []
    offset = 0
    while True:
        page = collection.get(
            where={"citekey": citekey},
            include=["embeddings"],
            limit=chroma_paging.PAGE_SIZE,
            offset=offset,
        )
        if not page["ids"]:
            break
        rows += [np.asarray(vector, dtype=np.float64) for vector in page["embeddings"]]
        offset += len(page["ids"])
    return np.stack(rows) if rows else np.empty((0, 0))


def shortlist(
    collection,
    embedder,
    citekeys: list[str],
    text: str,
    limit: int,
    vectors: dict[str, Any] | None = None,
) -> list[str]:
    """`citekeys`, ranked by how close the collection's own chunks put
    them to `text`, capped at `limit`.

    The section is chunked and encoded once. Each source's chunk vectors
    are fetched once into `vectors` (the caller keeps it for one scan) and
    ranked here by squared L2, Chroma's own space for this collection, so
    the order is the one a filtered query gives, computed exactly (#1529).
    Each source is ranked on its own nearest chunk, so one long source
    cannot take every slot (#954). Only distances are used: chunks carry no
    page, so ranking documents is all this can honestly answer.
    """
    import numpy as np

    from chitragupta.core.corpus.enrich import embed_index

    if len(citekeys) <= 1:
        # Nothing to rank.
        return list(citekeys)
    chunks = embed_index.chunk_text(text)
    if not chunks:
        return list(citekeys)[:limit]
    if vectors is None:
        vectors = {}
    section = np.asarray(embedder.encode_lists(chunks), dtype=np.float64)
    section_norms = (section**2).sum(axis=1)[:, None]
    best: dict[str, float] = {}
    for citekey in citekeys:
        if citekey not in vectors:
            vectors[citekey] = source_vectors(collection, citekey)
        source = vectors[citekey]
        if len(source):
            squared = section_norms + (source**2).sum(axis=1)[None, :] - 2.0 * section @ source.T
            best[citekey] = float(squared.min())
    ranked = sorted(best, key=best.__getitem__)
    # A citekey with no chunk (PDF never parsed) ranks last rather than
    # vanishing, so it only takes a slot no embedded source wanted.
    ranked += [key for key in citekeys if key not in best]
    return ranked[:limit]


def absent_citekeys(collection, citekeys) -> set[str]:
    """Which of `citekeys` own no chunk in `collection` at all.

    A metadata-only `get`. `shortlist`'s capped list cannot answer this:
    an unembedded source past the cap is silently absent (#499).
    """
    if not citekeys:
        return set()
    # Sorted, since a set's order is unstable across runs. Paged: SQLite's
    # limit counts the chunks coming back, not the keys asked (#581).
    hits = chroma_paging.all_rows(
        collection, where={"citekey": {"$in": sorted(citekeys)}}, include=["metadatas"]
    )
    present = {m.get("citekey") for m in hits["metadatas"]}
    return set(citekeys) - present
