"""The cross-encoder that reorders `embed_index.search()`'s over-fetched passages before the
per-citekey cap (#380).
"""

from chitragupta.core import config
from chitragupta.core.corpus import reranker


def rerank(query: str, hits: list[dict]) -> list[dict]:
    """The *ordering* is the contract. Total, not thresholded: a cross-encoder's logit is
    uncalibrated across models.
    """
    if not hits:
        return hits
    scores = reranker.load_reranker(config.RERANK_MODEL).predict(
        [(query, hit["snippet"]) for hit in hits]
    )
    return [hit for _score, hit in sorted(zip(scores, hits), key=lambda pair: -pair[0])]
