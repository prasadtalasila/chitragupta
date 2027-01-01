"""Each source's sentence vectors, kept between scans under `content/overlap/`: safe to delete."""

import contextlib
import hashlib
import io
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.citekey_safety import citekey_path


def path_for(citekey: str) -> Path:
    return citekey_path(config.OVERLAP_DIR / "vectors", citekey, ".npz")


# The texts themselves, so a re-parse, new windowing or another model each miss.
def _key(texts: list[str]) -> str:
    digest = hashlib.sha256()
    for part in [config.EMBEDDING_MODEL, *texts]:
        raw = part.encode("utf-8", "surrogatepass")
        digest.update(len(raw).to_bytes(8, "big") + raw)
    return digest.hexdigest()


def _load(path: Path, key: str) -> Any:
    import numpy as np

    try:
        with np.load(path, allow_pickle=False) as stored:
            return stored["vectors"] if str(stored["key"]) == key else None
    except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile):
        return None


def _save(path: Path, key: str, vectors: Any) -> None:
    import numpy as np

    buffer = io.BytesIO()
    np.savez(buffer, key=np.array(key), vectors=vectors)
    with contextlib.suppress(OSError):
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomically(path, buffer.getvalue())


def cached(citekey: str, texts: list[str], encode: Callable[[list[str]], Any]) -> Any:
    path, key = path_for(citekey), _key(texts)
    vectors = _load(path, key)
    if vectors is None:
        vectors = encode(texts)
        _save(path, key, vectors)
    return vectors
