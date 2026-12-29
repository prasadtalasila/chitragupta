"""The short digest of a text that a dossier's stamp, a snapshot and a book's sign-off record."""

import hashlib


def digest(text: str) -> str:
    """Order-sensitive, unlike `dossier.digest`: an outline's order is part of what is approved."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
