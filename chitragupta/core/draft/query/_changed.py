"""One digest over the parsed corpus, so a saved query can say the corpus changed since."""

import hashlib
from pathlib import Path

from chitragupta.core import config, ledger_paths
from chitragupta.core.citekey_safety import citekey_path
from chitragupta.core.corpus.passages import sidecar_path
from chitragupta.core.draft.query._collections import parsed_rows
from chitragupta.core.draft.query._passages import Mode

# Content, not a time, decides; size and time only save reading an unchanged file again.
_READ: dict[Path, tuple[int, int, str]] = {}


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _file(path: Path | None) -> str:
    """Empty for a file that is not there."""
    try:
        if path is None:
            return ""
        stat = path.stat()
        held = _READ.get(path)
        if held is None or held[:2] != (stat.st_size, stat.st_mtime_ns):
            held = _READ[path] = (stat.st_size, stat.st_mtime_ns, _digest(path))
        return held[2]
    except OSError:
        return ""


def corpus_digest(mode: Mode, slug: str | None = None) -> str:
    """Every parsed paper counts, in the collection `slug` or not: each moves a word's weight."""
    whole = hashlib.sha256()
    if mode == "semantic":
        whole.update(f"model {config.EMBEDDING_MODEL}\n".encode())
    if slug is not None:
        members = sorted(row["citekey"] for row in parsed_rows(slug))
        whole.update(f"collection {' '.join(members)}\n".encode())
    for row in parsed_rows(None):
        citekey = row["citekey"]
        files = (
            ledger_paths.parsed_file(row["parsed_path"]),
            sidecar_path(citekey),
            citekey_path(config.DOCLING_DIR, citekey, ".passages.json"),
        )
        whole.update(" ".join([citekey, *map(_file, files)]).encode() + b"\n")
    return whole.hexdigest()
