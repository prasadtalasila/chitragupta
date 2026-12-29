"""Papers ranked by meaning. The embedding index knows no page, so each chunk it returns is traced
to the paper's numbered passage that shares its wording.
"""

import importlib.util
import re
from typing import TypedDict

from chitragupta.core import config, install
from chitragupta.core.corpus.passages import Passage, structural_passages
from chitragupta.core.draft.query._collections import parsed_rows
from chitragupta.core.draft.query._passages import (
    PASSAGES_PER_PAPER,
    QueryPassage,
    Shown,
    by_paper,
)
from chitragupta.core.corpus.retrieval.passages_cache import passage_stats
from chitragupta.core.refusals import NotFound, ToolMissing

SHARED_RUNS = 5
RUN_WORDS = 6
NO_PACKAGES = "Semantic search needs the enrich packages, which this Python does not have. {remedy}"
NO_INDEX = (
    "Semantic search is off: this project has no embedding index. "
    "Run Maintain › Sync and enrich with the embed stage."
)
NO_COLLECTION = (
    "The embedding index was built with another model. "
    "Run Maintain › Sync and enrich with the embed stage."
)

_WORD = re.compile(r"[a-z0-9]+")


class SemanticState(TypedDict):
    available: bool
    # Why it is not, with what to run.
    reason: str | None


def _no_packages() -> str:
    return NO_PACKAGES.format(remedy=install.enrich_remedy())


def semantic_state() -> SemanticState:
    """Read on every page load, so it opens no index and imports no model."""
    reason = None
    if not all(importlib.util.find_spec(name) for name in ("chromadb", "sentence_transformers")):
        reason = _no_packages()
    elif not config.CHROMA_DIR.is_dir():
        reason = NO_INDEX
    return SemanticState(available=reason is None, reason=reason)


def _refuse_unavailable() -> None:
    reason = semantic_state()["reason"]
    if reason:
        raise NotFound(reason)


def _runs(text: str) -> set[tuple[str, ...]]:
    words = _WORD.findall(text.lower())
    return {tuple(words[i : i + RUN_WORDS]) for i in range(len(words) - RUN_WORDS + 1)}


class _Tracer:
    """One paper's passages are read once for all of its chunks."""

    def __init__(self) -> None:
        self._papers: dict[str, list[tuple[int, Passage, set[tuple[str, ...]]]]] = {}

    def trace(self, hit: dict) -> Shown:
        citekey = hit["citekey"]
        if citekey not in self._papers:
            passages = structural_passages(citekey) or []
            # The ones keyword search ranks: never a bibliography entry, which a pick would file
            # as this paper's own evidence.
            self._papers[citekey] = [
                (stat["i"], passages[stat["i"]], _runs(passages[stat["i"]].text))
                for stat in passage_stats(passages)
            ]
        said = _runs(hit["chunk"])
        shared = [len(said & runs) for _, _, runs in self._papers[citekey]]
        most = max(shared, default=0)
        if most < SHARED_RUNS:
            return Shown(citekey, "chunk", hit["index"], hit["chunk"], None)
        index, passage, _ = self._papers[citekey][shared.index(most)]
        return Shown(citekey, "passage", index, passage.text, passage.page)


def semantic_papers(
    query: str, k: int, slug: str | None = None
) -> tuple[list[str], dict[str, list[QueryPassage]]]:
    """At most `k` papers by their best chunk. Refused, never answered by keywords, when semantic
    search is not available.
    """
    parsed = {row["citekey"] for row in parsed_rows(slug)}
    if not query.strip():
        return [], {}
    _refuse_unavailable()
    if slug is not None and not parsed:
        return [], {}
    from chitragupta.core.corpus.enrich import embed_index

    try:
        hits = embed_index.search(
            query,
            k=k * config.EMBED_MAX_PASSAGES_PER_SOURCE,
            whole=True,
            citekeys=None if slug is None else parsed,
        )
    except embed_index.IndexNotBuilt as exc:
        raise NotFound(NO_COLLECTION) from exc
    except ImportError as exc:
        raise NotFound(_no_packages()) from exc
    except RuntimeError as exc:  # a model that will not load, or a GPU with no room left
        raise ToolMissing(str(exc)) from exc
    tracer = _Tracer()
    papers: dict[str, list[Shown]] = {}
    for hit in hits:
        citekey = hit["citekey"]
        # A departed paper's chunks stay until the next enrich.
        if citekey not in parsed or (citekey not in papers and len(papers) == k):
            continue
        held = papers.setdefault(citekey, [])
        if len(held) < PASSAGES_PER_PAPER and (shown := tracer.trace(hit)) not in held:
            held.append(shown)
    return list(papers), by_paper([shown for held in papers.values() for shown in held])
