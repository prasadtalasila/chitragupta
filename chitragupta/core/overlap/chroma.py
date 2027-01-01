"""The only module in tier 3 that reaches the optional embedding stack, so every other part of it
stays stdlib-only and testable with no model.
"""

import re
from typing import Any

from chitragupta.core import chroma_paging
from chitragupta.core import config
from chitragupta.core.overlap import vector_cache


def optional_stack() -> tuple[Any, Any] | None:
    """`None` if the enrich extra is not installed. `get_client_and_model()` cannot
    serve as this probe: it raises and creates `content/chroma/`.
    """
    try:
        import chromadb
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return None
    return chromadb, SentenceTransformer


_COLLECTION_PREFIX = "corpus"


def collection_name() -> str:
    """Public so `core/review/verbatim_check/_embed_match.py` asks rather than recomputing the rule.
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


def built_collection(chromadb_module) -> Any:
    """`None` when it does not exist or is empty. Never `get_or_create_collection`: an empty
    collection would make "enrich never ran" look like a tier that found nothing.
    """
    if not config.CHROMA_DIR.is_dir():
        return None
    forget_open_indexes()
    collection = existing_collection(chromadb_module.PersistentClient(path=str(config.CHROMA_DIR)))
    return collection if collection is not None and collection.count() else None


# chromadb keeps one open index per directory for the life of the process and does not see what
# another process's `enrich` added, so a long-running caller must drop it.
def forget_open_indexes() -> None:
    try:
        from chromadb.api.client import SharedSystemClient
    except ImportError:
        return
    SharedSystemClient.clear_system_cache()


def existing_collection(client) -> Any:
    """Asked, never created. Shared with `embed_index.search()`."""
    wanted = collection_name()
    # chromadb 0.5 lists objects, 1.0 bare names; both handled.
    names = {getattr(existing, "name", existing) for existing in client.list_collections()}
    return client.get_collection(wanted) if wanted in names else None


def corpus_key() -> str:
    """Works without the enrich group; `recheck` records it so a baseline can tell a model change
    from an edit.
    """
    return collection_name()


class Embedder:
    """Loaded on first use: a scan with nothing to do must not load the model. Each method is a seam
    a test replaces with a fake that may return plain lists.
    """

    def __init__(self, model=None) -> None:
        self._model = model
        self._seen: dict[str, Any] = {}

    @property
    def model(self) -> Any:
        if self._model is None:
            _client, self._model = get_client_and_model()
        return self._model

    def encode(self, texts: list[str]) -> Any:
        import numpy as np

        new = [text for text in dict.fromkeys(texts) if text not in self._seen]
        rows: Any = []
        if new:
            # Normalized, so a dot product is the cosine.
            rows = self.model.encode(new, show_progress_bar=False, normalize_embeddings=True)
        if len(new) != len(texts):
            known = dict(zip(new, rows)) if new else {}
            rows = np.stack([known[t] if t in known else self._seen[t] for t in texts])
        # Rows of the returned array, so the memo holds no second copy.
        self._seen.update(zip(texts, rows))
        return rows

    def encode_source(self, citekey: str, texts: list[str]) -> Any:
        return vector_cache.cached(citekey, texts, self.encode)

    def encode_lists(self, texts: list[str]) -> list[list[float]]:
        return self.encode(texts).tolist()

    def similarity(self, left, right) -> list[list[float]]:
        return (left @ right.T).tolist()


def source_vectors(collection, citekey: str) -> Any:
    """`(n_chunks, dim)` float64, or `(0, 0)`. Paged, and ended by an empty page rather than a short
    one.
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
    """`citekeys`, ranked by how close their nearest chunk is to `text`, capped at `limit`.
    Ranked by squared L2, Chroma's own space, so the order is the one a filtered query gives.
    `vectors` caches each source for one scan. Only distances are used: chunks carry no page.
    """
    import numpy as np

    from chitragupta.core.corpus.enrich.embed_text import chunk_text

    if len(citekeys) <= 1:
        return list(citekeys)
    chunks = chunk_text(text)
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
    # A citekey with no chunk ranks last rather than vanishing.
    ranked += [key for key in citekeys if key not in best]
    return ranked[:limit]


def absent_citekeys(collection, citekeys) -> set[str]:
    """`shortlist`'s capped list cannot answer this: an unembedded source past the cap is silently
    absent.
    """
    if not citekeys:
        return set()
    # Sorted, since a set's order is unstable across runs. Paged: SQLite's limit counts the chunks
    # coming back.
    hits = chroma_paging.all_rows(
        collection, where={"citekey": {"$in": sorted(citekeys)}}, include=["metadatas"]
    )
    present = {m.get("citekey") for m in hits["metadatas"]}
    return set(citekeys) - present
