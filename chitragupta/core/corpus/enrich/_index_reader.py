"""The embedding index opened for reading, loaded once and never created on the way (#853): an index
created empty would turn "run the embed stage" into "the index found nothing".
"""

import functools
import sys
from typing import Any

from chitragupta.core import config
from chitragupta.core import install
from chitragupta.core import overlap_chroma
from chitragupta.core.refusals import NotFound


class IndexNotBuilt(NotFound):
    """No index, or none for the configured model: not an empty answer."""


# Keyed on both values explicitly, or it would serve the first project's index for the whole
# process.
@functools.lru_cache(maxsize=1)
def _handles(chroma_dir: str, model_id: str) -> tuple[Any, Any]:
    import chromadb
    from sentence_transformers import SentenceTransformer

    return chromadb.PersistentClient(path=chroma_dir), SentenceTransformer(model_id)


def open_for_search() -> tuple[Any, Any]:
    """Raises `IndexNotBuilt`, or `ImportError` without the enrich stack, never a logged warning:
    skills reach this through `python -c`, where a warning is hidden and an empty result reads as
    "nothing found".
    """
    if not config.CHROMA_DIR.is_dir():
        raise IndexNotBuilt(
            f"no embedding index at {config.CHROMA_DIR}, so nothing was searched. "
            "Run the enrich `embed` stage first, or search with "
            "`python -m chitragupta.draft retrieve search`."
        )
    if overlap_chroma.optional_stack() is None:
        raise ImportError(
            f"the embedding index at {config.CHROMA_DIR} needs the enrich stack "
            f"(chromadb, sentence-transformers), which {sys.executable} cannot import. "
            f"Run the search with .venv-full/bin/python, or {install.enrich_remedy()}"
        )
    client, model = _handles(str(config.CHROMA_DIR), config.EMBEDDING_MODEL)
    collection = overlap_chroma.existing_collection(client)
    if collection is None:
        raise IndexNotBuilt(
            f"no {overlap_chroma.corpus_key()} collection in {config.CHROMA_DIR}, so nothing "
            "was searched. Run the enrich `embed` stage for this model first, or search with "
            "`python -m chitragupta.draft retrieve search`."
        )
    return collection, model
