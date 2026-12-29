"""The short digest of a text that a dossier's stamp, a snapshot and a book's sign-off record."""

import hashlib
from pathlib import Path


def digest(text: str) -> str:
    """Order-sensitive, unlike `dossier.digest`: an outline's order is part of what is approved."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
