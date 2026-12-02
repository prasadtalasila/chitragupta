"""The embedding index opened for reading: what `embed_index.search()`
queries, loaded once and never created on the way (#853).

Borrowing the writer's helper loaded a model per `search()` call (once per
claim in `review coverage`) and created an empty directory and collection,
turning "run the embed stage" into "the index found nothing". This caches
the pair and opens only what exists, saying what is missing.
"""

import functools
import logging
import sys
from typing import Any

from chitragupta.core import config
from chitragupta.core import install
from chitragupta.core import overlap_chroma

logger = logging.getLogger("chitragupta.enrich.embed_index")


# Keyed on both values explicitly: tests patch them and an env var can
# change them, so a key on neither would serve the first project's index
# for the whole process. `maxsize=1`: one index is searched at a time.
@functools.lru_cache(maxsize=1)
def _handles(chroma_dir: str, model_id: str) -> tuple[Any, Any]:
    """The Chroma client and embedding model for one index and model."""
    import chromadb
    from sentence_transformers import SentenceTransformer

    return chromadb.PersistentClient(path=chroma_dir), SentenceTransformer(model_id)


def open_for_search() -> "tuple[Any, Any] | None":
    """`(collection, model)` for the configured index and model, or
    `None`, with a warning naming what is missing, when the index
    directory or this model's collection does not exist.

    An interpreter without the enrich stack raises instead: skills reach
    this through `python -c`, where `logging_setup`'s NullHandler hides
    a warning and an empty result reads as "nothing found"."""
    if not config.CHROMA_DIR.is_dir():
        logger.warning(
            "no embedding index at %s -- run the enrich `embed` stage first", config.CHROMA_DIR
        )
        return None
    if overlap_chroma.optional_stack() is None:
        raise ImportError(
            f"the embedding index at {config.CHROMA_DIR} needs the enrich stack "
            f"(chromadb, sentence-transformers), which {sys.executable} cannot import. "
            f"Run the search with .venv-full/bin/python, or {install.enrich_remedy()}"
        )
    client, model = _handles(str(config.CHROMA_DIR), config.EMBEDDING_MODEL)
    collection = overlap_chroma.existing_collection(client)
    if collection is None:
        logger.warning(
            "no %s collection in %s -- run the enrich `embed` stage for this model first",
            overlap_chroma.corpus_key(),
            config.CHROMA_DIR,
        )
        return None
    return collection, model
