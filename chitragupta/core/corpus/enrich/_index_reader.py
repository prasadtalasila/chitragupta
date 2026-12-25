"""The embedding index opened for reading, loaded once and never created on the way (#853): an index
created empty would turn "run the embed stage" into "the index found nothing".
"""

import functools
import sys
from pathlib import Path
from typing import Any

from chitragupta.core.progname import prog_for
from chitragupta.core import config
from chitragupta.core import install
from chitragupta.core import overlap_chroma
from chitragupta.core.refusals import NotFound


class IndexNotBuilt(NotFound):
    """No index, or none for the configured model: not an empty answer."""


_OPENED: dict[str, tuple[int, int] | None] = {}


def _stamp(chroma_dir: str) -> tuple[int, int] | None:
    try:
        found = Path(chroma_dir, "chroma.sqlite3").stat()
    except OSError:
        return None
    return found.st_size, found.st_mtime_ns


# Each keyed on its value explicitly, or it would serve the first project's index for the whole
# process.
@functools.lru_cache(maxsize=1)
def _client(chroma_dir: str) -> Any:
    import chromadb

    client = chromadb.PersistentClient(path=chroma_dir)
    # Opening writes the file and a query does not, so this is taken after it.
    _OPENED[chroma_dir] = _stamp(chroma_dir)
    return client


@functools.lru_cache(maxsize=1)
def _model(model_id: str) -> Any:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_id)


def rebuilt() -> bool:
    """Whether another process wrote the index since this one opened it."""
    chroma_dir = str(config.CHROMA_DIR)
    return chroma_dir in _OPENED and _OPENED[chroma_dir] != _stamp(chroma_dir)


def forget_client() -> None:
    _client.cache_clear()
    _OPENED.clear()


def open_for_search() -> tuple[Any, Any]:
    """Raises `IndexNotBuilt`, or `ImportError` without the enrich stack, never a logged warning:
    skills reach this through `python -c`, where a warning is hidden and an empty result reads as
    "nothing found".
    """
    if not config.CHROMA_DIR.is_dir():
        raise IndexNotBuilt(
            f"no embedding index at {config.CHROMA_DIR}, so nothing was searched. "
            "Run the enrich `embed` stage first, or search with "
            f"`{prog_for('draft')} retrieve search`."
        )
    if overlap_chroma.optional_stack() is None:
        raise ImportError(
            f"the embedding index at {config.CHROMA_DIR} needs the enrich stack "
            f"(chromadb, sentence-transformers), which {sys.executable} cannot import. "
            f"Run the search with .venv-full/bin/python, or {install.enrich_remedy()}"
        )
    client, model = _client(str(config.CHROMA_DIR)), _model(config.EMBEDDING_MODEL)
    collection = overlap_chroma.existing_collection(client)
    if collection is None:
        raise IndexNotBuilt(
            f"no {overlap_chroma.corpus_key()} collection in {config.CHROMA_DIR}, so nothing "
            "was searched. Run the enrich `embed` stage for this model first, or search with "
            f"`{prog_for('draft')} retrieve search`."
        )
    return collection, model
