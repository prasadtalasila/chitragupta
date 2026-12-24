"""BERTopic clustering over the corpus. On a handful of documents HDBSCAN legitimately puts
everything in the outlier topic (-1): report that honestly rather than lowering
`[enrich].topic_min_cluster_size` to force clusters. Topic ids are not stable between runs. Vectors
are re-encoded rather than pooled from Chroma, so this stage does not depend on `embed` having run.
"""

import json
from typing import Any

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.corpus.enrich import doc_vectors, embed_index, topic_labels
from chitragupta.core.corpus.enrich.corpus import CorpusDoc


def _unit(matrix) -> Any:
    """A zero row is left alone, matching nothing."""
    import numpy as np

    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms > 0)


# Recorded beside the memberships; bump when the weight arithmetic changes.
MEMBERSHIP_MECHANISM = "centroid-cosine-centred-v2"


def topic_descriptors(embeddings, topics: list) -> tuple[list[int], Any, Any]:
    """`(ids, matrix)`, each vector its members' centroid. Centring is load-bearing: in a
    one-subject corpus raw cosines bunch together. The outlier topic has no descriptor: -1 means "no
    topic", and would drag centroids back to the mean.
    """
    import numpy as np

    assigned = np.asarray([int(t) for t in topics])
    ids = sorted(set(assigned.tolist()) - {-1})
    centred = np.asarray(embeddings, dtype=float)
    centred = centred - centred.mean(axis=0)
    descriptors = np.array([centred[assigned == topic_id].mean(axis=0) for topic_id in ids])
    return ids, centred, descriptors


def topic_memberships(embeddings, citekeys: list, topics: list) -> "dict | None":
    """`assignments` is which cluster a document was put in (density); `memberships` is what the
    paper is about (similarity to each descriptor). They can differ, but the assigned topic is
    always present in memberships so the file never contradicts itself. None when the feature is off
    or every document is an outlier.
    """
    if not config.TOPIC_DISTRIBUTION:
        return None
    ids, centred, descriptors = topic_descriptors(embeddings, topics)
    if not ids:
        return None

    similarity = _unit(centred) @ _unit(descriptors).T
    index = {topic_id: column for column, topic_id in enumerate(ids)}
    memberships = {}
    for citekey, assigned, row in zip(citekeys, (int(t) for t in topics), similarity):
        ranked = sorted(
            (
                (str(ids[column]), round(float(weight), 6))
                for column, weight in enumerate(row)
                if weight > 0.0
            ),
            key=lambda item: (-item[1], item[0]),
        )
        best = ranked[0][1] if ranked else 0.0
        kept = [pair for pair in ranked if pair[1] >= best * config.TOPIC_MEMBERSHIP_RATIO]
        kept = dict(kept[: config.TOPIC_MEMBERSHIP_MAX])
        # The assigned topic is a membership by construction (see above).
        if assigned != -1:
            kept.setdefault(str(assigned), round(float(row[index[assigned]]), 6))
        if kept:
            memberships[citekey] = dict(sorted(kept.items(), key=lambda kv: -kv[1]))
    return memberships


def _fit(texts: list, embeddings, model) -> tuple[Any, list[int]]:
    from bertopic import BERTopic
    from hdbscan import HDBSCAN
    from umap import UMAP

    # UMAP's spectral initialization raises unless n_neighbors < n_samples and n_components + 1 <
    # n_samples. These clamps may only ever reduce config's granularity on a small corpus, never
    # cap a large one.
    n_docs = len(texts)
    umap_model = UMAP(
        n_neighbors=min(config.TOPIC_NEIGHBORS, n_docs - 1),
        n_components=min(5, max(2, n_docs - 2)),
        min_dist=0.0,
        metric="cosine",
        random_state=42,
    )
    hdbscan_model = HDBSCAN(
        min_cluster_size=max(2, min(config.TOPIC_MIN_CLUSTER_SIZE, n_docs // 2)),
        min_samples=max(1, min(config.TOPIC_MIN_SAMPLES, n_docs - 1)),
        metric="euclidean",
        cluster_selection_method="eom",
        prediction_data=True,
    )

    # vectorizer_model decides only what a topic is *called* (see topic_labels.py).
    topic_model = BERTopic(
        embedding_model=model,
        umap_model=umap_model,
        hdbscan_model=hdbscan_model,
        vectorizer_model=topic_labels.vectorizer(),
        calculate_probabilities=False,
        verbose=False,
    )
    return topic_model, topic_model.fit_transform(texts, embeddings)[0]


def run_topic_model(docs: list[CorpusDoc]) -> dict:
    """Unseeded, always: steering with `zeroshot_topic_list` absorbs documents HDBSCAN never sees,
    and enough seeds crash the fit. Seeds are matched separately by topic_seeding.py against the
    same vectors.
    """
    import numpy as np

    doc_texts = doc_vectors.corpus_texts(docs)

    if len(doc_texts) < 2:
        raise ValueError(
            f"Need at least 2 documents with text to run BERTopic; got {len(doc_texts)}"
        )

    _client, model = embed_index.get_client_and_model()

    cache = doc_vectors.document_embeddings(doc_texts, model)

    # A document that chunked to nothing is absent from the cache.
    citekeys = [citekey for citekey in doc_texts if citekey in cache]
    if len(citekeys) < 2:
        raise ValueError(
            f"Need at least 2 documents with embeddable text to run BERTopic; got {len(citekeys)}"
        )
    texts = [doc_texts[d] for d in citekeys]
    embeddings = np.array([cache[d] for d in citekeys])

    topic_model, topics = _fit(texts, embeddings, model)

    result = {
        "n_docs": len(texts),
        "assignments": dict(zip(citekeys, [int(t) for t in topics])),
        "topic_info": json.loads(topic_model.get_topic_info().to_json(orient="records")),
        # Recorded so `topic_converge.py` can refuse vectors re-embedded under a different model or
        # pooling method (#504).
        "embedding_model": config.EMBEDDING_MODEL,
        "embedding_method": doc_vectors.EMBED_METHOD,
    }
    memberships = topic_memberships(embeddings, citekeys, topics)
    if memberships is not None:
        result["memberships"] = memberships
        result["membership_mechanism"] = MEMBERSHIP_MECHANISM
    config.TOPICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(config.TOPICS_PATH, json.dumps(result, indent=2))
    return result
