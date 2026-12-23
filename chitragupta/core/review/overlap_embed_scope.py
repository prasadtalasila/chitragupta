"""Whether the embedding tier can run for a draft, and what it needs when it can."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from chitragupta.core import config
from chitragupta.core import install, overlap_chroma
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.review import overlap_segments


@dataclass
class Scope:
    """Source vectors and sentences fetched so far live for one scan (#1529)."""

    citekeys_by_section: dict[str, list[str]]
    collection: object
    connection: Any
    embedder: overlap_chroma.Embedder = field(default_factory=overlap_chroma.Embedder)
    source_vectors: dict[str, Any] = field(default_factory=dict)
    sentences: dict[str, list[overlap_segments.SourceSentence]] = field(default_factory=dict)

    def sentences_of(self, citekey: str) -> list[overlap_segments.SourceSentence]:
        """Empty for a source this tier cannot compare with."""
        if citekey not in self.sentences:
            self.sentences[citekey] = overlap_segments.source_sentences(self.connection, citekey)
        return self.sentences[citekey]

    # Every caller of `open_scope` owns what it opened (#516).
    def close(self) -> None:
        self.connection.close()


def unavailable_reason(draft: Path) -> str | None:
    """`None` when it can run. A sentence, since each way it is unavailable wants a different
    fix.
    """
    scope, reason = open_scope(draft)
    if scope is not None:
        scope.close()
    return reason


def open_scope(draft: Path) -> tuple[Scope | None, str | None]:
    """`(None, reason)` when it cannot run. Cheapest checks first: no dossier is decided before
    anything imports torch.
    """
    scoped, reason = _dossier_scope(draft)
    if scoped is None:
        return None, reason

    stack = overlap_chroma.optional_stack()
    if stack is None:
        return None, (
            "the enrichment layer is not installed; it adds the "
            "chromadb/sentence-transformers stack this tier embeds with. Run, "
            f"{install.enrich_remedy()}."
        )

    collection = overlap_chroma.built_collection(stack[0])
    if collection is None:
        return None, (
            f"{config.CHROMA_DIR} holds no embedded corpus for "
            f"{config.EMBEDDING_MODEL} -- run `python -m chitragupta.enrich` to build it"
        )
    # Read-only: `ledger.connect()` is a writer, and this review aid must never take the write lock
    # or create the ledger (#516).
    try:
        connection = ledger.read_connection()
    except ledger.NoLedger as exc:
        return None, " ".join(str(exc).split("\n"))
    return Scope(scoped, collection, connection), None


def _dossier_scope(draft: Path) -> tuple[dict[str, list[str]] | None, str | None]:
    """A draft outside `content/drafts/`, or a dossier with no citekeys, is not an error: most
    drafts are in that state.
    """
    try:
        directory = dossier.dossier_dir(Path(draft))
    except dossier.DossierError:
        return None, (
            "the draft is not under content/drafts/, so it has no dossier -- "
            "this tier compares each section against the citekeys its dossier records"
        )
    mapping = {
        title: keys for title, keys in dossier.citekeys_by_section(directory).items() if keys
    }
    if not mapping:
        return None, (
            f"{directory}/sections.md records no citekeys for any section -- "
            "this tier compares each section against the sources it was written from, "
            "and never against the whole corpus (docs/PLAGIARISM-DESIGN.md)"
        )
    return mapping, None
