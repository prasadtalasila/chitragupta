"""The embedding index opened for reading, loaded once and never created on the way (#853): an index
created empty would turn "run the embed stage" into "the index found nothing".
"""

import functools
import logging
import sys
from typing import Any

from chitragupta.core import config
from chitragupta.core import install
from chitragupta.core import overlap_chroma

logger = logging.getLogger("chitragupta.enrich.embed_index")


# Keyed on both values explicitly, or it would serve the first project's index for the whole
# process.
@functools.lru_cache(maxsize=1)
def _handles(chroma_dir: str, model_id: str) -> tuple[Any, Any]:
    import chromadb
    from sentence_transformers import SentenceTransformer

    return chromadb.PersistentClient(path=chroma_dir), SentenceTransformer(model_id)


def open_for_search() -> "tuple[Any, Any] | None":
    """`None`, with a warning naming what is missing, when the index directory or this model's
    collection does not exist. An interpreter without the enrich stack raises instead: skills reach
    this through `python -c`, where a warning is hidden and an empty result reads as "nothing
    found".
    """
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
